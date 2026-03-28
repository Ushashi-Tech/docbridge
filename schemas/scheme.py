from pydantic import BaseModel
from typing import Optional

class Scheme(BaseModel):
    id: str
    name: str
    name_bengali: Optional[str] = None
    ministry: str
    state: str                      # "central" or state name e.g. "west_bengal"
    category: str                   # education, housing, health, agriculture, etc.
    description: str
    benefits: str
    eligibility_text: str
    documents_required: list[str]
    application_process: str
    official_url: str
    office_contact: Optional[str] = None

    # Structured eligibility rules for scoring engine
    eligibility_rules: Optional[dict] = None
    # e.g. {"min_age": 18, "max_income": 300000, "caste": ["SC","ST","OBC"], "gender": "any"}

    def to_chunk_text(self) -> str:
        """Produce the text blob that gets embedded into FAISS."""
        return f"""Scheme: {self.name}
Ministry/Dept: {self.ministry}
State: {self.state}
Category: {self.category}

Description: {self.description}

Benefits: {self.benefits}

Who is eligible: {self.eligibility_text}

Documents needed: {', '.join(self.documents_required)}

How to apply: {self.application_process}
"""
