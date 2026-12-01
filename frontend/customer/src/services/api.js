export const API_URL=import.meta.env.VITE_API_URL||(import.meta.env.DEV?"http://localhost:8000/api/v1":"");
export async function postReturn(data){const r=await fetch(`${API_URL}/returns/`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});return r.json();}
