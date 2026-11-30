from pydantic import BaseModel
from typing import List

# 定义列表里的单个商品结构
class ProductItem(BaseModel):
    id: int
    title: str
    price: str  # 对外传字符串（如 "25.00"）
    category_name: str
    seller_name: str
    status: str

# 定义分页数据包裹结构
class ProductListData(BaseModel):
    page: int
    page_size: int
    total: int
    items: List[ProductItem]

class ProductDetailData(BaseModel):
    id: int
    title: str
    price: str
    category_name: str
    seller_name: str
    description: str
    contact_info: str | None = None  # 如果是下架状态，这个字段返回 None
    status: str
    images: List[str] = []           # 商品图片的 URL 列表

class ProductOffShelfData(BaseModel):
    id: int
    status: str

class ProductUpdate(BaseModel):
    title: str | None = None
    price: str | None = None
    description: str | None = None
    category_id: int | None = None

class ProductCreate(BaseModel):
    title: str
    price: str
    description: str
    category_id: int
    contact_info: str
    images: List[str] = []  # 接收图片 URL 列表