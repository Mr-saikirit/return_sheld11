from pydantic import BaseModel
class ReturnRequest(BaseModel): customer_id:int; order_id:int; product_id:int; return_reason:str; is_returnable:bool=True; previous_returns:int=0; previous_refunds:int=0; order_value:float=0; days_since_purchase:int=7; evidence_quality:float=.5; repeated_reason:bool=False
