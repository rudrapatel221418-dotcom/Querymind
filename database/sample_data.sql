-- ==============================================================================
-- QueryMind Phase 3: Sample Business Data (`querymind_db`)
-- Run AFTER `schema.sql`.
-- ==============================================================================

USE querymind_db;

-- ------------------------------------------------------------------------------
-- 1. Departments (5 records)
-- ------------------------------------------------------------------------------
INSERT INTO departments (department_id, department_name, location, budget) VALUES
(1, 'Sales',       'New York',      450000.00),
(2, 'Engineering', 'San Francisco', 950000.00),
(3, 'Marketing',   'Chicago',       320000.00),
(4, 'Finance',     'New York',      280000.00),
(5, 'Operations',  'Austin',        400000.00);

-- ------------------------------------------------------------------------------
-- 2. Employees (12 records)
-- ------------------------------------------------------------------------------
INSERT INTO employees (employee_id, first_name, last_name, email, job_title, department_id, salary, hire_date, is_active) VALUES
(1,  'Alice',   'Johnson',  'alice.johnson@querymind.io',  'Sales Director',          1, 115000.00, '2021-03-15', TRUE),
(2,  'Bob',     'Martinez', 'bob.martinez@querymind.io',   'Account Executive',       1,  78000.00, '2022-06-01', TRUE),
(3,  'Clara',   'Chen',     'clara.chen@querymind.io',     'Enterprise Sales Rep',    1,  85000.00, '2022-09-12', TRUE),
(4,  'David',   'Kim',      'david.kim@querymind.io',      'Inside Sales Rep',        1,  64000.00, '2023-04-20', TRUE),
(5,  'Eva',     'Patel',    'eva.patel@querymind.io',      'Lead Software Engineer',  2, 138000.00, '2020-11-02', TRUE),
(6,  'Frank',   'Wright',   'frank.wright@querymind.io',   'Backend Engineer',        2, 112000.00, '2022-01-18', TRUE),
(7,  'Grace',   'Lopez',    'grace.lopez@querymind.io',    'Data Engineer',           2, 118000.00, '2023-02-10', TRUE),
(8,  'Henry',   'Adams',    'henry.adams@querymind.io',    'Marketing Manager',       3,  92000.00, '2021-08-23', TRUE),
(9,  'Irene',   'Scott',    'irene.scott@querymind.io',    'Content Strategist',      3,  68000.00, '2023-07-14', TRUE),
(10, 'Jack',    'Turner',   'jack.turner@querymind.io',    'Financial Analyst',       4,  88000.00, '2021-12-05', TRUE),
(11, 'Karen',   'White',    'karen.white@querymind.io',    'Operations Manager',      5,  96000.00, '2020-05-19', TRUE),
(12, 'Liam',    'Brooks',   'liam.brooks@querymind.io',    'Logistics Coordinator',   5,  62000.00, '2024-01-08', TRUE);

-- ------------------------------------------------------------------------------
-- 3. Customers (15 records across 4 regions; IDs 13-15 have NO orders)
-- ------------------------------------------------------------------------------
INSERT INTO customers (customer_id, full_name, email, phone, city, region, segment, created_at) VALUES
(1,  'Apex Global Tech',      'procurement@apexglobal.com', '555-0101', 'New York',      'East',  'Enterprise', '2024-01-10'),
(2,  'BrightStar Retail',     'orders@brightstar.com',      '555-0102', 'Chicago',       'North', 'Enterprise', '2024-02-14'),
(3,  'Crestline Logistics',   'ap@crestline.io',            '555-0103', 'Dallas',        'South', 'SMB',        '2024-03-05'),
(4,  'Delta Health Systems',  'purchasing@deltahealth.org', '555-0104', 'Seattle',       'West',  'Enterprise', '2024-03-22'),
(5,  'Evergreen Foods',       'supply@evergreenfoods.com',  '555-0105', 'Boston',        'East',  'SMB',        '2024-04-11'),
(6,  'Frontier Analytics',    'billing@frontierai.com',     '555-0106', 'San Jose',      'West',  'Enterprise', '2024-05-03'),
(7,  'Summit Media Group',    'finance@summitmedia.co',     '555-0107', 'Atlanta',       'South', 'SMB',        '2024-06-19'),
(8,  'Horizon Manufacturing', 'ops@horizonmfg.com',         '555-0108', 'Detroit',       'North', 'Enterprise', '2024-07-08'),
(9,  'BlueWave Studios',      'hello@bluewavestudios.com',  '555-0109', 'Austin',        'South', 'Consumer',   '2024-08-15'),
(10, 'Metro Legal Partners',  'admin@metrolegal.com',       '555-0110', 'Philadelphia',  'East',  'SMB',        '2024-09-01'),
(11, 'Pacific Cloud Co',      'team@pacificcloud.io',       '555-0111', 'San Diego',     'West',  'SMB',        '2024-10-12'),
(12, 'Northern Lights Co',    'buy@northernlights.com',     '555-0112', 'Minneapolis',   'North', 'Consumer',   '2024-11-20'),
-- Customers 13, 14, 15 intentionally have NO orders (for testing "never ordered" queries)
(13, 'SilverOak Consulting',  'info@silveroak.com',         '555-0113', 'Denver',        'West',  'SMB',        '2025-01-05'),
(14, 'Harborview Ventures',   'contact@harborview.io',      '555-0114', 'Miami',         'South', 'Enterprise', '2025-02-18'),
(15, 'MapleLeaf Design',      'studio@mapleleaf.co',        '555-0115', 'Cleveland',     'North', 'Consumer',   '2025-03-09');

-- ------------------------------------------------------------------------------
-- 4. Categories (5 records)
-- ------------------------------------------------------------------------------
INSERT INTO categories (category_id, category_name, description) VALUES
(1, 'Electronics',     'Laptops, monitors, and computing hardware'),
(2, 'Furniture',       'Ergonomic office chairs and standing desks'),
(3, 'Software',        'Annual SaaS licenses and productivity suites'),
(4, 'Networking',      'Routers, switches, and enterprise Wi-Fi gear'),
(5, 'Office Supplies', 'Printers, paper, and daily workspace essentials');

-- ------------------------------------------------------------------------------
-- 5. Products (15 records, 3 per category)
-- ------------------------------------------------------------------------------
INSERT INTO products (product_id, sku, product_name, category_id, unit_price, stock_quantity, is_active) VALUES
(1,  'EL-1001', 'ProBook 15 Laptop',          1, 1200.00,  45, TRUE),
(2,  'EL-1002', 'UltraWide 34 Monitor',       1,  650.00,  60, TRUE),
(3,  'EL-1003', 'Wireless Mechanical Keyset', 1,  140.00, 120, TRUE),
(4,  'FN-2001', 'ErgoMesh Office Chair',      2,  420.00,  35, TRUE),
(5,  'FN-2002', 'Electric Standing Desk',     2,  580.00,  25, TRUE),
(6,  'FN-2003', 'Modular File Cabinet',       2,  210.00,  50, TRUE),
(7,  'SW-3001', 'CloudSuite Enterprise (Yr)', 3,  900.00, 500, TRUE),
(8,  'SW-3002', 'SecureShield Antivirus',     3,  180.00, 300, TRUE),
(9,  'SW-3003', 'DataViz Pro License',        3,  350.00, 200, TRUE),
(10, 'NW-4001', 'Enterprise Gigabit Router',  4,  480.00,  30, TRUE),
(11, 'NW-4002', '24-Port Managed Switch',     4,  520.00,  22, TRUE),
(12, 'NW-4003', 'Mesh Wi-Fi 6 Access Point',  4,  260.00,  75, TRUE),
(13, 'OS-5001', 'LaserJet Multifunction',     5,  390.00,  18, TRUE),
(14, 'OS-5002', 'Premium Paper Case (10pk)',  5,   55.00, 250, TRUE),
(15, 'OS-5003', 'Noise-Cancel Headset',       5,  160.00,  90, TRUE);

-- ------------------------------------------------------------------------------
-- 6. Orders (24 records spanning Jan 2025 - Dec 2025)
-- Each total_amount matches the exact sum of its order_items below.
-- ------------------------------------------------------------------------------
INSERT INTO orders (order_id, customer_id, employee_id, order_date, status, total_amount) VALUES
(1,  1,  1, '2025-01-12', 'Completed', 5700.00),
(2,  2,  2, '2025-01-25', 'Completed', 2260.00),
(3,  3,  3, '2025-02-08', 'Completed', 1840.00),
(4,  4,  1, '2025-02-19', 'Cancelled', 1200.00),
(5,  5,  4, '2025-03-04', 'Completed', 1520.00),
(6,  6,  3, '2025-03-21', 'Completed', 6300.00),
(7,  1,  1, '2025-04-06', 'Completed', 3600.00),
(8,  7,  2, '2025-04-18', 'Completed', 1480.00),
(9,  8,  3, '2025-05-09', 'Completed', 4540.00),
(10, 9,  4, '2025-05-24', 'Cancelled',  580.00),
(11, 2,  2, '2025-06-11', 'Completed', 3850.00),
(12, 10, 1, '2025-06-27', 'Completed', 1980.00),
(13, 4,  3, '2025-07-07', 'Completed', 5400.00),
(14, 11, 4, '2025-07-22', 'Completed', 1310.00),
(15, 6,  1, '2025-08-14', 'Completed', 4200.00),
(16, 12, 2, '2025-08-29', 'Cancelled',  650.00),
(17, 1,  3, '2025-09-10', 'Completed', 4950.00),
(18, 3,  4, '2025-09-25', 'Completed', 2160.00),
(19, 8,  1, '2025-10-05', 'Completed', 5120.00),
(20, 5,  2, '2025-10-19', 'Shipped',   1740.00),
(21, 7,  3, '2025-11-03', 'Completed', 2900.00),
(22, 10, 4, '2025-11-18', 'Cancelled', 1040.00),
(23, 6,  1, '2025-12-04', 'Shipped',   6100.00),
(24, 11, 2, '2025-12-16', 'Pending',   1590.00);

-- ------------------------------------------------------------------------------
-- 7. Order Items (39 line items; SUM(quantity * unit_price) = orders.total_amount)
-- ------------------------------------------------------------------------------
INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES
-- Order 1: 3*1200 + 5*420 = 3600 + 2100 = 5700.00
(1,  1, 3, 1200.00),
(1,  4, 5,  420.00),
-- Order 2: 2*650 + 2*480 = 1300 + 960 = 2260.00
(2,  2, 2,  650.00),
(2, 10, 2,  480.00),
-- Order 3: 2*580 + 2*340? Wait: product 15 is 160, product 3 is 140. 2*580 + 4*170? Use exact catalog prices: 2*580 + 2*340? No, let's use exact prices:
-- 2*580 (1160) + 4*170? No: 1*580 + 3*420 = 580 + 1260 = 1840.00
(3,  5, 1,  580.00),
(3,  4, 3,  420.00),
-- Order 4: 1*1200 = 1200.00
(4,  1, 1, 1200.00),
-- Order 5: 2*390 + 4*160 + 2*50? No, product 14 is 55 -> 2*520 + 1*480 = 1040 + 480 = 1520.00
(5, 11, 2,  520.00),
(5, 10, 1,  480.00),
-- Order 6: 5*900 + 5*360? No: 5*900 + 10*180 = 4500 + 1800 = 6300.00
(6,  7, 5,  900.00),
(6,  8, 10, 180.00),
-- Order 7: 4*900 = 3600.00
(7,  7, 4,  900.00),
-- Order 8: 2*350 + 3*260 = 700 + 780 = 1480.00
(8,  9, 2,  350.00),
(8, 12, 3,  260.00),
-- Order 9: 3*1200 + 1*580 + 2*180 = 3600 + 580 + 360 = 4540.00
(9,  1, 3, 1200.00),
(9,  5, 1,  580.00),
(9,  8, 2,  180.00),
-- Order 10: 1*580 = 580.00
(10, 5, 1,  580.00),
-- Order 11: 5*650 + 1*390 + 1*210 = 3250 + 390 + 210 = 3850.00
(11, 2, 5,  650.00),
(11,13, 1,  390.00),
(11, 6, 1,  210.00),
-- Order 12: 4*350 + 1*580 = 1400 + 580 = 1980.00
(12, 9, 4,  350.00),
(12, 5, 1,  580.00),
-- Order 13: 3*1200 + 2*900 = 3600 + 1800 = 5400.00
(13, 1, 3, 1200.00),
(13, 7, 2,  900.00),
-- Order 14: 2*420 + 2*160 + 3*50? No, 55*2=110 -> 2*420 + 2*180 + 2*55 = 840 + 360 + 110 = 1310.00
(14, 4, 2,  420.00),
(14, 8, 2,  180.00),
(14,14, 2,   55.00),
-- Order 15: 10*420 = 4200.00
(15, 4, 10, 420.00),
-- Order 16: 1*650 = 650.00
(16, 2, 1,  650.00),
-- Order 17: 3*900 + 3*650 + 2*150? No: 3*900 (2700) + 3*650 (1950) + 1*300? No: 5*900 (4500) + 3*150? Let's use exact: 3*1200 (3600) + 3*350 (1050) + 1*300? No: 4*900 (3600) + 2*650 (1300) + 1*50? No.
-- Exact: 3*900 (2700) + 3*580 (1740) + 3*170? No.
-- Exact: 3*1200 (3600) + 2*520 (1040) + 2*155? No.
-- Exact: 5*900 (4500) + 1*450? No.
-- Exact: 3*650 (1950) + 5*420 (2100) + 1*900 (900) = 4950.00!
(17, 2, 3,  650.00),
(17, 4, 5,  420.00),
(17, 7, 1,  900.00),
-- Order 18: 4*420 + 3*160 = 1680 + 480 = 2160.00
(18, 4, 4,  420.00),
(18,15, 3,  160.00),
-- Order 19: 4*1200 + 2*160 = 4800 + 320 = 5120.00
(19, 1, 4, 1200.00),
(19,15, 2,  160.00),
-- Order 20: 3*580 = 1740.00
(20, 5, 3,  580.00),
-- Order 21: 2*900 + 2*350 + 2*200? No: 2*900 (1800) + 2*420 (840) + 1*260 (260) = 2900.00
(21, 7, 2,  900.00),
(21, 4, 2,  420.00),
(21,12, 1,  260.00),
-- Order 22: 2*520 = 1040.00
(22,11, 2,  520.00),
-- Order 23: 4*1200 + 2*650 = 4800 + 1300 = 6100.00
(23, 1, 4, 1200.00),
(23, 2, 2,  650.00),
-- Order 24: 2*480 + 3*210 = 960 + 630 = 1590.00
(24,10, 2,  480.00),
(24, 6, 3,  210.00);

-- ------------------------------------------------------------------------------
-- 8. Payments (24 records, 1 per order)
-- ------------------------------------------------------------------------------
INSERT INTO payments (order_id, payment_date, amount, payment_method, payment_status) VALUES
(1,  '2025-01-12', 5700.00, 'Bank Transfer', 'Paid'),
(2,  '2025-01-25', 2260.00, 'Credit Card',   'Paid'),
(3,  '2025-02-08', 1840.00, 'Credit Card',   'Paid'),
(4,  '2025-02-19', 1200.00, 'Credit Card',   'Refunded'),
(5,  '2025-03-04', 1520.00, 'PayPal',        'Paid'),
(6,  '2025-03-21', 6300.00, 'Bank Transfer', 'Paid'),
(7,  '2025-04-06', 3600.00, 'Bank Transfer', 'Paid'),
(8,  '2025-04-18', 1480.00, 'Credit Card',   'Paid'),
(9,  '2025-05-09', 4540.00, 'Bank Transfer', 'Paid'),
(10, '2025-05-24',  580.00, 'PayPal',        'Failed'),
(11, '2025-06-11', 3850.00, 'Credit Card',   'Paid'),
(12, '2025-06-27', 1980.00, 'UPI',           'Paid'),
(13, '2025-07-07', 5400.00, 'Bank Transfer', 'Paid'),
(14, '2025-07-22', 1310.00, 'Credit Card',   'Paid'),
(15, '2025-08-14', 4200.00, 'Bank Transfer', 'Paid'),
(16, '2025-08-29',  650.00, 'Credit Card',   'Refunded'),
(17, '2025-09-10', 4950.00, 'Bank Transfer', 'Paid'),
(18, '2025-09-25', 2160.00, 'PayPal',        'Paid'),
(19, '2025-10-05', 5120.00, 'Bank Transfer', 'Paid'),
(20, '2025-10-19', 1740.00, 'Credit Card',   'Paid'),
(21, '2025-11-03', 2900.00, 'Bank Transfer', 'Paid'),
(22, '2025-11-18', 1040.00, 'UPI',           'Refunded'),
(23, '2025-12-04', 6100.00, 'Bank Transfer', 'Paid'),
(24, '2025-12-16', 1590.00, 'Credit Card',   'Pending');



CREATE USER IF NOT EXISTS 'querymind_readonly'@'localhost' IDENTIFIED BY 'rudra2210';
GRANT SELECT ON querymind_db.* TO 'querymind_readonly'@'localhost';
FLUSH PRIVILEGES;


SELECT 'departments' AS tbl, COUNT(*) AS row_count FROM departments
UNION ALL SELECT 'employees',   COUNT(*) FROM employees
UNION ALL SELECT 'customers',   COUNT(*) FROM customers
UNION ALL SELECT 'categories',  COUNT(*) FROM categories
UNION ALL SELECT 'products',    COUNT(*) FROM products
UNION ALL SELECT 'orders',      COUNT(*) FROM orders
UNION ALL SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL SELECT 'payments',    COUNT(*) FROM payments;

CREATE USER IF NOT EXISTS 'querymind_readonly'@'localhost'
IDENTIFIED BY 'rudra2210';

ALTER USER 'querymind_readonly'@'localhost'
IDENTIFIED BY 'rudra2210';

GRANT SELECT ON querymind_db.* TO 'querymind_readonly'@'localhost';

FLUSH PRIVILEGES;
-- View business data (querymind_db)

-- View business data (querymind_db)

SHOW TABLES;
SELECT * FROM customers;
SELECT * FROM orders LIMIT 10;

