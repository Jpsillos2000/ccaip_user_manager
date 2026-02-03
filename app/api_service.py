# app/api_service.py
import os
import requests
from dotenv import load_dotenv

def fetch_api_data(url_key, data_type):
    """
    Função pura para buscar dados da API. 
    Independente de PyQt5, pode ser usada no Desktop ou na Web.
    """
    load_dotenv()
    target_url = os.getenv(url_key)
    TOKEN = os.getenv("TOKEN")

    if not target_url or not TOKEN:
        raise ValueError(f"Variável {url_key} ou TOKEN não encontrada no .env")

    headers = {'Authorization': f'Basic {TOKEN}'}
    response = requests.get(target_url, headers=headers, timeout=20)
    response.raise_for_status()
    
    api_response = response.json()
    
    data_list = []
    if isinstance(api_response, list):
        data_list = api_response
    elif isinstance(api_response, dict):
        possible_keys = ['data', 'agents', 'teams']
        for key in possible_keys:
            if key in api_response and isinstance(api_response[key], list):
                data_list = api_response[key]
                break
    
    if data_type == 'template' and not data_list:
        raise ValueError("A resposta do template não é uma lista válida ou está vazia.")
        
    return data_list
