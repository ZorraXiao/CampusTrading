USE campus_trading_platform;

ALTER TABLE lost_found_items
    ADD COLUMN image_content_type VARCHAR(32) NULL COMMENT '失物照片的实际 MIME 类型',
    ADD COLUMN image_data MEDIUMBLOB NULL COMMENT '失物照片原始文件',
    ADD CONSTRAINT chk_lost_found_image CHECK (
        (image_data IS NULL AND image_content_type IS NULL)
        OR (image_data IS NOT NULL AND image_content_type IS NOT NULL
            AND image_content_type IN ('image/jpeg', 'image/png', 'image/webp'))
    );
