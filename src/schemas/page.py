
from pydantic import BaseModel, ConfigDict


class PageBase (BaseModel):
    """Base of pagination schemas; can be built from object attributes."""
    model_config = ConfigDict(from_attributes=True)

class PageInfo(PageBase):
    """Pagination data returned together with a list of records.

    Attributes:
        has_more:       True if there are records after the current page.
        has_prev:       True if there are records before the current page.
        page_size:      Maximum number of records on a page.
        curr_page:      Number of the current page, starting from 1.
        total_records:  Number of records matching the query.
        total_pages:    Number of pages for the query.
    """
    has_more: bool
    has_prev: bool
    page_size: int
    curr_page: int
    total_records: int
    total_pages: int