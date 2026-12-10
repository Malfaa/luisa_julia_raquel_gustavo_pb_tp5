from pydantic import BaseModel, ConfigDict, Field


class PredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # [CORREÇÃO TP2/Q3]: rejeita mensagens vazias e entradas excessivamente grandes
    message: str = Field(min_length=1, max_length=2000)


class PredictResponse(BaseModel):
    id: int
    message: str
    intent: str


class PredictionDetailResponse(BaseModel):
    # [CORREÇÃO TP5 / OBS-01]: omite owner_id na serialização do modelo ORM Prediction
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    intent: str


class ClassifyRequest(BaseModel):
    # remove espaços das pontas, então uma mensagem só com espaços cai no min_length
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=1000)


class ClassifyResponse(BaseModel):
    intent: str
    probability: float
