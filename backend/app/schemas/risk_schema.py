from pydantic import BaseModel
class RiskResponse(BaseModel): risk_score:int; risk_level:str; action:str; reasons:list[str]; risk_factors:list[str]; return_id:int|None=None
