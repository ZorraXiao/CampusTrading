from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, MEDIUMBLOB

metadata = MetaData()
unsigned_id = BigInteger().with_variant(BIGINT(unsigned=True), "mysql")
utc_timestamp = DateTime().with_variant(DATETIME(fsp=3), "mysql")

lost_found_items = Table(
    "lost_found_items",
    metadata,
    Column("id", unsigned_id.with_variant(Integer(), "sqlite"), primary_key=True),
    Column("publisher_id", unsigned_id, nullable=False),
    Column("item_type", String(5), nullable=False),
    Column("item_name", String(64), nullable=False),
    Column("location", String(100), nullable=False),
    Column("contact_info", String(100), nullable=False),
    Column("description", Text, nullable=False),
    Column("image_content_type", String(32)),
    Column("image_data", LargeBinary().with_variant(MEDIUMBLOB(), "mysql")),
    Column("status", String(9), nullable=False),
    Column("resolved_at", utc_timestamp),
    Column("created_at", utc_timestamp, nullable=False),
    Column("updated_at", utc_timestamp, nullable=False),
    Column("moderation_status", String(10), nullable=False),
    Column("taken_down_reason", String(255)),
    Column("is_deleted", Boolean, nullable=False),
)

# Only the columns needed to display a publisher's name are used here.
publishers = Table(
    "users",
    metadata,
    Column("id", unsigned_id, primary_key=True),
    Column("nickname", String(32), nullable=False),
)
