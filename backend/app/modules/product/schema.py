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