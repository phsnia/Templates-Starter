-- =========================================
-- 1. PRODUCT
-- =========================================
CREATE TABLE `product` (
    `id` varchar(36) PRIMARY KEY,
    `sku` varchar(100) NOT NULL UNIQUE,
    `name` varchar(255) NOT NULL,
    `description` text,
    `price` decimal(12, 2) NOT NULL DEFAULT 0,
    `is_active` boolean DEFAULT true,
    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
    `updated_at` datetime DEFAULT CURRENT_TIMESTAMP
);

-- =========================================
-- 2. WAREHOUSE
-- =========================================
CREATE TABLE `warehouse` (
    `id` varchar(36) PRIMARY KEY,
    `name` varchar(255) NOT NULL,
    `code` varchar(100) NOT NULL UNIQUE,
    `address` text,
    `is_active` boolean DEFAULT true,
    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
    `updated_at` datetime DEFAULT CURRENT_TIMESTAMP
);

-- =========================================
-- 3. INVENTORY
-- =========================================
CREATE TABLE `inventory` (
    `id` varchar(36) PRIMARY KEY,
    `product_id` varchar(36) NOT NULL,
    `warehouse_id` varchar(36) NOT NULL,

    `quantity` int NOT NULL DEFAULT 0,
    `reserved_quantity` int NOT NULL DEFAULT 0,

    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
    `updated_at` datetime DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (`product_id`, `warehouse_id`),

    CHECK (`quantity` >= 0),
    CHECK (`reserved_quantity` >= 0),
    CHECK (`reserved_quantity` <= `quantity`)
);

CREATE INDEX `idx_inventory_product`
ON `inventory` (`product_id`);

CREATE INDEX `idx_inventory_warehouse`
ON `inventory` (`warehouse_id`);

-- =========================================
-- 4. STOCK MOVEMENT
-- =========================================
CREATE TABLE `stock_movement` (
    `id` varchar(36) PRIMARY KEY,

    `product_id` varchar(36) NOT NULL,
    `warehouse_id` varchar(36) NOT NULL,

    `type` varchar(30) NOT NULL,
    `quantity` int NOT NULL,

    `reference_id` varchar(36),
    `note` text,

    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,

    CHECK (`type` IN ('IN', 'OUT', 'ADJUSTMENT', 'TRANSFER_IN', 'TRANSFER_OUT')),
    CHECK (`quantity` > 0)
);

CREATE INDEX `idx_stock_movement_product`
ON `stock_movement` (`product_id`);

CREATE INDEX `idx_stock_movement_warehouse`
ON `stock_movement` (`warehouse_id`);

CREATE INDEX `idx_stock_movement_created`
ON `stock_movement` (`created_at`);

CREATE INDEX `idx_stock_movement_reference`
ON `stock_movement` (`reference_id`);
