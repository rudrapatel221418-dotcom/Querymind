"""
Automatic database schema discovery and retrieval module for QueryMind (Phase 5).

Purpose:
    Uses SQLAlchemy's `inspect()` to automatically extract tables, columns,
    data types, primary keys, and foreign-key relationships from MySQL,
    caches the structured metadata, and retrieves only the relevant tables
    for a given natural-language question.
"""

import re
from typing import Any, Dict, List, Optional, Set

from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from app.database.db_connection import biz_engine


class SchemaManager:
    """Discovers, caches, formats, and retrieves relevant database schema metadata."""

    def __init__(self, engine: Engine = biz_engine) -> None:
        self.engine = engine
        self._cached_schema: Optional[Dict[str, Any]] = None

    def extract_schema(self) -> Dict[str, Any]:
        """
        Inspect the connected MySQL database and build a structured schema dict.

        Returns:
            {
                "tables": {
                    "table_name": {
                        "columns": [
                            {"name": str, "type": str, "nullable": bool, "is_pk": bool, "is_fk": bool}
                        ],
                        "primary_keys": [str, ...],
                        "foreign_keys": [
                            {"column": str, "referred_table": str, "referred_column": str}
                        ],
                    },
                    ...
                },
                "relationships": [
                    {"from_table": str, "from_column": str, "to_table": str, "to_column": str}
                ],
            }
        """
        inspector = inspect(self.engine)
        table_names = sorted(inspector.get_table_names())

        tables: Dict[str, Any] = {}
        relationships: List[Dict[str, str]] = []

        for table_name in table_names:
            # 1. Primary keys
            pk_info = inspector.get_pk_constraint(table_name) or {}
            pk_columns = set(pk_info.get("constrained_columns") or [])

            # 2. Foreign keys
            fk_list = inspector.get_foreign_keys(table_name) or []
            fk_columns: Set[str] = set()
            table_fks: List[Dict[str, str]] = []

            for fk in fk_list:
                referred_table = fk.get("referred_table", "")
                constrained_cols = fk.get("constrained_columns") or []
                referred_cols = fk.get("referred_columns") or []

                for src_col, ref_col in zip(constrained_cols, referred_cols):
                    fk_columns.add(src_col)
                    table_fks.append(
                        {
                            "column": src_col,
                            "referred_table": referred_table,
                            "referred_column": ref_col,
                        }
                    )
                    relationships.append(
                        {
                            "from_table": table_name,
                            "from_column": src_col,
                            "to_table": referred_table,
                            "to_column": ref_col,
                        }
                    )

            # 3. Columns and data types
            raw_columns = inspector.get_columns(table_name)
            columns_data: List[Dict[str, Any]] = []
            for col in raw_columns:
                col_name = col["name"]
                col_type = str(col["type"])
                columns_data.append(
                    {
                        "name": col_name,
                        "type": col_type,
                        "nullable": bool(col.get("nullable", True)),
                        "is_pk": col_name in pk_columns,
                        "is_fk": col_name in fk_columns,
                    }
                )

            tables[table_name] = {
                "columns": columns_data,
                "primary_keys": sorted(pk_columns),
                "foreign_keys": table_fks,
            }

        return {"tables": tables, "relationships": relationships}

    def get_schema(self, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Return the cached structured schema, or extract it if not cached yet.
        """
        if self._cached_schema is None or force_refresh:
            self._cached_schema = self.extract_schema()
        return self._cached_schema

    def refresh_schema(self) -> Dict[str, Any]:
        """Clear the cache and re-inspect the database schema."""
        return self.get_schema(force_refresh=True)

    def format_schema_description(
        self,
        table_names: Optional[List[str]] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Convert structured schema metadata into a clean, human- and LLM-readable string.

        Args:
            table_names: Optional subset of tables to include. Includes all if None.
            schema: Optional pre-loaded schema dict (uses cache if None).
        """
        schema_data = schema or self.get_schema()
        all_tables = schema_data["tables"]

        if table_names is None:
            selected_tables = list(all_tables.keys())
        else:
            selected_set = set(table_names)
            selected_tables = [t for t in all_tables if t in selected_set]

        if not selected_tables:
            return "No permitted tables available."

        lines: List[str] = []
        selected_lookup = set(selected_tables)

        for table_name in selected_tables:
            table_info = all_tables[table_name]
            lines.append(f"Table: {table_name}")
            for col in table_info["columns"]:
                tags: List[str] = []
                if col["is_pk"]:
                    tags.append("Primary Key")
                if col["is_fk"]:
                    tags.append("Foreign Key")
                tag_text = f" ({', '.join(tags)})" if tags else ""
                lines.append(f"- {col['name']}: {col['type']}{tag_text}")
            lines.append("")  # Blank line between tables

        # Include relationships where both tables are in the selected subset
        relevant_rels = [
            rel
            for rel in schema_data["relationships"]
            if rel["from_table"] in selected_lookup
            and rel["to_table"] in selected_lookup
        ]

        if relevant_rels:
            lines.append("Relationships:")
            for rel in relevant_rels:
                lines.append(
                    f"{rel['from_table']}.{rel['from_column']} -> "
                    f"{rel['to_table']}.{rel['to_column']}"
                )

        return "\n".join(lines).strip()

    def get_relevant_tables(
        self,
        question: str,
        allowed_tables: Optional[List[str]] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> List[str]:
        """
        Select relevant tables for a user question using keyword + 1-hop FK matching.

        Steps:
            1. Match question words against table names and column names.
            2. Expand matched tables by 1 hop along foreign-key relationships
               so required JOIN bridge tables are included automatically.
            3. Fall back to all permitted tables if no keywords matched.
        """
        schema_data = schema or self.get_schema()
        all_tables = schema_data["tables"]
        permitted = set(allowed_tables) if allowed_tables is not None else set(all_tables.keys())

        tokens = self._tokenize(question)
        matched_tables: Set[str] = set()

        for table_name in permitted:
            table_info = all_tables.get(table_name)
            if not table_info:
                continue

            # Check table name (and simple singular form, e.g., customers -> customer)
            table_variants = self._word_variants(table_name)
            if tokens & table_variants:
                matched_tables.add(table_name)
                continue

            # Check column names (split snake_case into words)
            for col in table_info["columns"]:
                col_variants = self._word_variants(col["name"])
                if tokens & col_variants:
                    matched_tables.add(table_name)
                    break

        # Fallback: if nothing matched, return all permitted tables
        if not matched_tables:
            return sorted(permitted)

        # 1-hop foreign-key neighbor expansion (filtered by permitted tables)
        expanded_tables = set(matched_tables)
        for rel in schema_data["relationships"]:
            src = rel["from_table"]
            dst = rel["to_table"]
            if src in matched_tables and dst in permitted:
                expanded_tables.add(dst)
            if dst in matched_tables and src in permitted:
                expanded_tables.add(src)

        return sorted(expanded_tables)

    def get_relevant_schema(
        self,
        question: str,
        allowed_tables: Optional[List[str]] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Return a readable schema description containing only relevant tables."""
        relevant_tables = self.get_relevant_tables(
            question=question,
            allowed_tables=allowed_tables,
            schema=schema,
        )
        return self.format_schema_description(
            table_names=relevant_tables,
            schema=schema,
        )

    # Common English stop-words to ignore during keyword matching
    STOP_WORDS: Set[str] = {
        "the", "and", "for", "with", "from", "are", "was", "were", "have",
        "has", "had", "that", "this", "what", "which", "who", "how", "show",
        "find", "list", "get", "give", "most", "all", "per", "each", "many",
        "much", "top", "best", "highest", "lowest", "total", "average",
    }

    @classmethod
    def _tokenize(cls, text: str) -> Set[str]:
        """Extract meaningful lowercase words (len >= 3) and singular forms."""
        raw_words = {
            w for w in re.findall(r"[a-z0-9]+", text.lower())
            if len(w) >= 3 and w not in cls.STOP_WORDS
        }
        expanded = set(raw_words)
        for word in raw_words:
            if len(word) > 3 and word.endswith("ies"):
                expanded.add(word[:-3] + "y")
            elif len(word) > 3 and word.endswith("s"):
                expanded.add(word[:-1])
        return expanded

    @staticmethod
    def _word_variants(identifier: str) -> Set[str]:
        """Split snake_case identifiers into lowercase tokens (len >= 3) + singular forms."""
        parts = [p for p in identifier.lower().split("_") if len(p) >= 3]
        variants = set(parts)
        variants.add(identifier.lower())
        for part in parts:
            if len(part) > 3 and part.endswith("ies"):
                variants.add(part[:-3] + "y")
            elif len(part) > 3 and part.endswith("s"):
                variants.add(part[:-1])
        return variants


# Shared default instance for the application
schema_manager = SchemaManager()
