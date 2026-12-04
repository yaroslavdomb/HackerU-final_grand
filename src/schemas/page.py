
from pydantic import BaseModel, ConfigDict


class PageBase (BaseModel):
    model_config = ConfigDict(from_attributes=True)

class PageInfo(PageBase):
    has_more: bool
    has_prev: bool
    page_size: int
    curr_page: int
    total_records: int
    total_pages: int