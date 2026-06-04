from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class RawSignal(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: str
    company_name: str
    company_domain: str
    signal_type: Literal["new_repo", "model_upload", "job_post", "funding", "news"]
    signal_detail: str
    detected_at: datetime
    source_url: str
    raw_metadata: dict
