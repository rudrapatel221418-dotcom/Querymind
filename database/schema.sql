-- ==============================================================================
-- QueryMind Phase 3: Business Database Schema (`querymind_db`)
-- Target RDBMS: MySQL 8.0+
-- ==============================================================================

CREATE DATABASE IF NOT EXISTS querymind_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE querymind_db;

-- Drop tables in reverse dependency order so the script can be re-run cleanly
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS employees;
DROP TABLE IF EXISTS departments;

-- ------------------------------------------------------------------------------
-- 1. departments
-- Stores company departments (e.g., Sales, Engineering, Finance).
-- ------------------------------------------------------------------------------
CREATE TABLE departments (
    department_id   INT AUTO_INCREMENT PRIMARY KEY,
    department_name VARCHAR(100) NOT NULL UNIQUE,
    location        VARCHAR(100) NOT NULL,
    budget          DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ------------------------------------------------------------------------------
-- 2. employees
-- Stores employee records linked to their department.
-- ------------------------------------------------------------------------------
CREATE TABLE employees (
    employee_id   INT AUTO_INCREMENT PRIMARY KEY,
    first_name    VARCHAR(60) NOT NULL,
    last_name     VARCHAR(60) NOT NULL,
    email         VARCHAR(120) NOT NULL UNIQUE,
    job_title     VARCHAR(100) NOT NULL,
    department_id INT NOT NULL,
    salary        DECIMAL(10, 2) NOT NULL,
    hire_date     DATE NOT NULL,
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT fk_employees_department
        FOREIGN KEY (department_id) REFERENCES departments(department_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE INDEX idx_employees_department ON employees(department_id);

-- ------------------------------------------------------------------------------
-- 3. customers
-- Stores business customers and their geographic region.
-- ------------------------------------------------------------------------------
CREATE TABLE customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name   VARCHAR(120) NOT NULL,
    email       VARCHAR(120) NOT NULL UNIQUE,
    phone       VARCHAR(30),
    city        VARCHAR(80) NOT NULL,
    region      ENUM('North', 'South', 'East', 'West') NOT NULL,
    segment     ENUM('Enterprise', 'SMB', 'Consumer') NOT NULL DEFAULT 'SMB',
    created_at  DATE NOT NULL
) ENGINE=InnoDB;

CREATE INDEX idx_customers_region ON customers(region);
CREATE INDEX idx_customers_segment ON customers(segment);

-- ------------------------------------------------------------------------------
-- 4. categories
-- Stores product categories (e.g., Electronics, Furniture, Software).
-- ------------------------------------------------------------------------------
CREATE TABLE categories (
    category_id   INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL UNIQUE,
    description   VARCHAR(255)
) ENGINE=InnoDB;

-- ------------------------------------------------------------------------------
-- 5. products
-- Stores sellable products, pricing, and inventory counts.
-- ------------------------------------------------------------------------------
CREATE TABLE products (
    product_id     INT AUTO_INCREMENT PRIMARY KEY,
    sku            VARCHAR(40) NOT NULL UNIQUE,
    product_name   VARCHAR(150) NOT NULL,
    category_id    INT NOT NULL,
    unit_price     DECIMAL(10, 2) NOT NULL,
    stock_quantity INT NOT NULL DEFAULT 0,
    is_active      BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT fk_products_category
        FOREIGN KEY (category_id) REFERENCES categories(category_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE INDEX idx_products_category ON products(category_id);

-- ------------------------------------------------------------------------------
-- 6. orders
-- Stores customer purchase orders, status, and handling sales employee.
-- ------------------------------------------------------------------------------
CREATE TABLE orders (
    order_id     INT AUTO_INCREMENT PRIMARY KEY,
    customer_id  INT NOT NULL,
    employee_id  INT NULL,
    order_date   DATE NOT NULL,
    status       ENUM('Pending', 'Shipped', 'Completed', 'Cancelled') NOT NULL DEFAULT 'Pending',
    total_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,

    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_orders_employee
        FOREIGN KEY (employee_id) REFERENCES employees(employee_id)
        ON UPDATE CASCADE
        ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_orders_employee ON orders(employee_id);
CREATE INDEX idx_orders_date ON orders(order_date);
CREATE INDEX idx_orders_status ON orders(status);

-- ------------------------------------------------------------------------------
-- 7. order_items
-- Line items linking each order to specific products and quantities.
-- ------------------------------------------------------------------------------
CREATE TABLE order_items (
    order_item_id INT AUTO_INCREMENT PRIMARY KEY,
    order_id      INT NOT NULL,
    product_id    INT NOT NULL,
    quantity      INT NOT NULL,
    unit_price    DECIMAL(10, 2) NOT NULL,

    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES orders(order_id)
        ON UPDATE CASCADE
        ON DELETE CASCADE,
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id) REFERENCES products(product_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE INDEX idx_order_items_order ON order_items(order_id);
CREATE INDEX idx_order_items_product ON order_items(product_id);

-- ------------------------------------------------------------------------------
-- 8. payments
-- Stores payment transactions associated with orders.
-- ------------------------------------------------------------------------------
CREATE TABLE payments (
    payment_id     INT AUTO_INCREMENT PRIMARY KEY,
    order_id       INT NOT NULL,
    payment_date   DATE NOT NULL,
    amount         DECIMAL(12, 2) NOT NULL,
    payment_method ENUM('Credit Card', 'Bank Transfer', 'PayPal', 'UPI') NOT NULL,
    payment_status ENUM('Paid', 'Pending', 'Failed', 'Refunded') NOT NULL DEFAULT 'Pending',

    CONSTRAINT fk_payments_order
        FOREIGN KEY (order_id) REFERENCES orders(order_id)
        ON UPDATE CASCADE
        ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE INDEX idx_payments_order ON payments(order_id);
CREATE INDEX idx_payments_status ON payments(payment_status);
CREATE INDEX idx_payments_date ON payments(payment_date);
