"""Tool: the model ends an investigation by submitting structured findings."""
from pydantic import BaseModel, Field

from ...domain.entities.models import Finding


class SubmitFindings(BaseModel):
    findings: list[Finding] = Field(
        description="Every comment that reports a test result, approval, implementation claim or defect "
                    "relevant to this requirement, including results for other releases/services/environments.")
