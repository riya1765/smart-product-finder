"""The data shapes passed between the steps. Pydantic checks them for us."""
from pydantic import BaseModel, Field, model_validator


class ParsedQuery(BaseModel):
    """'light laptop under 50k' -> text='light laptop', max_price=50000"""

    text: str
    min_price: float | None = Field(default=None, ge=0)
    max_price: float | None = Field(default=None, ge=0)
    category: str | None = None
    brand: str | None = None
    min_rating: float | None = Field(default=None, ge=0, le=5)

    @model_validator(mode="after")
    def limits_make_sense(self):
        if None not in (self.min_price, self.max_price) and self.min_price > self.max_price:
            raise ValueError("The minimum price is higher than the maximum price.")
        return self

    def limits(self) -> dict:
        """Only the hard limits that are switched on."""
        return self.model_dump(exclude={"text"}, exclude_none=True)


class Product(BaseModel):
    id: str
    name: str
    brand: str
    category: str
    category_path: str
    price: float
    rating: float | None = None
    description: str
    specs: dict[str, str]
    source: str  # which dataset, and so how old the price is
    similarity: float = 0.0


class Result(BaseModel):
    product: Product
    reason: str


class SearchResponse(BaseModel):
    understood: ParsedQuery
    results: list[Result]
    message: str | None = None
