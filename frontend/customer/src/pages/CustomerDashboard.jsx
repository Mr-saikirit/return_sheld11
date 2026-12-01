import React,{useState,useEffect} from 'react';
const API=import.meta.env.VITE_API_URL||(import.meta.env.DEV?'http://localhost:8000/api/v1':'');
export default function Page(){ return <div style={{padding:24,fontFamily:'Arial'}}><h1>Return Shield</h1><p>CustomerDashboard</p><a href="/">Home</a></div> }
