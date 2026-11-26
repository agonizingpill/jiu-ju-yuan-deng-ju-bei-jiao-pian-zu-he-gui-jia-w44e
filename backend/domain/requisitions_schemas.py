from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Band = Annotated[float, Field(ge=0, le=1)]


class LampTarget(BaseModel):
    """走台灯位：按复测曲线或直接给出四波段目标，并附该灯色差上限。"""

    model_config = ConfigDict(extra="forbid")
    name: Code
    curve: Code | None = None
    target: Annotated[list[Band], Field(min_length=4, max_length=4)] | None = None
    limit: Annotated[float, Field(ge=0, le=10)]

    @model_validator(mode='after')
    def one_target(self):
        if (self.curve is None) == (self.target is None):
            raise ValueError('每个灯位须给出目标曲线或四波段目标之一')
        return self


class SubmitRequisition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Code
    box: Code
    lamps: Annotated[list[LampTarget], Field(min_length=1, max_length=24)]
