# web/main.py
import os
import sys
import io
import pandas as pd
import json
import copy
from typing import List, Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Adiciona a raiz do projeto ao path para importar de 'app'
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.logic.data_processor import processar_dataframe
from app.api_service import fetch_api_data

app = FastAPI(title="CCAIP User Manager Web")

# Serve arquivos estáticos (HTML, JS, CSS)
app.mount("/static", StaticFiles(directory="web/static"), name="static")

# Mock de estado temporário (em produção usaríamos Redis ou Sessão)
# Para este protótipo, vamos manter em memória
app_state = {
    "template": None,
    "teams": [],
    "team_id_map": {},
    "platform_users_map": {},
    "email_to_name_map": {},
    "ramais_existentes": set(),
    "processed_users": []
}

@app.get("/api/config")
async def get_config():
    """Carrega as configurações iniciais das APIs."""
    try:
        # Carrega Template
        template_data = fetch_api_data("TEMPLATE_API_URL", "template")
        app_state["template"] = copy.deepcopy(template_data[0])
        
        # Carrega Times
        teams_data = fetch_api_data("TEAMS_API_URL", "teams")
        app_state["teams"] = teams_data
        
        # Processa mapeamentos
        app_state["team_id_map"] = {team['name']: team['id'] for team in teams_data if 'id' in team and 'name' in team}
        app_state["platform_users_map"] = {}
        app_state["email_to_name_map"] = {}
        app_state["ramais_existentes"] = set()
        
        for team in teams_data:
            team_info = {'name': team.get('name')}
            for assignee in team.get('assignees', []):
                fn, ln = assignee.get('first_name', ''), assignee.get('last_name', '')
                if not fn: continue
                lookup_key = f"{fn} {ln}".strip()
                if lookup_key not in app_state["platform_users_map"]:
                    app_state["platform_users_map"][lookup_key] = []
                app_state["platform_users_map"][lookup_key].append(team_info)
                
                email = assignee.get('email')
                if email:
                    app_state["email_to_name_map"][str(email).strip().lower()] = lookup_key
                
                ramal = assignee.get('extension_number')
                if ramal:
                    app_state["ramais_existentes"].add(str(ramal))
        
        return {"status": "success", "message": "Configurações carregadas com sucesso"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/process")
async def process_file(
    file: UploadFile = File(...), 
    modo: str = Form("inclusao"), 
    gerar_ramais: bool = Form(False)
):
    """Processa o arquivo Excel enviado."""
    if not app_state["template"]:
        raise HTTPException(status_code=400, detail="Configurações não carregadas. Chame /api/config primeiro.")
    
    try:
        contents = await file.read()
        # Lê todas as abas, header na linha 3 (índice 2) ou detecção inteligente
        # Reaproveitamos a lógica do carregar_xlsx mas adaptada
        all_sheets = pd.read_excel(io.BytesIO(contents), sheet_name=None, header=None)
        dfs_to_concat = []

        for _, df in all_sheets.items():
            header_idx = -1
            for i in range(min(20, len(df))):
                row_vals = df.iloc[i].astype(str).str.strip().str.lower()
                if row_vals.isin(['email', 'e-mail']).any():
                    header_idx = i
                    break
            
            if header_idx != -1:
                df.columns = df.iloc[header_idx]
                df = df.iloc[header_idx+1:].reset_index(drop=True)
            elif len(df) > 2:
                df.columns = df.iloc[2]
                df = df.iloc[3:].reset_index(drop=True)
            
            df = df.loc[:, df.columns.notna()]
            dfs_to_concat.append(df)
            
        combined_df = pd.concat(dfs_to_concat, ignore_index=True)
        
        campos_obrigatorios = ['email'] if modo == 'depara' else None
        
        novos, nao_encontrados, times_sem_id = processar_dataframe(
            combined_df, 
            app_state["template"], 
            app_state["platform_users_map"],
            gerar_ramais=gerar_ramais,
            ramais_existentes=app_state["ramais_existentes"].copy(),
            team_id_map=app_state["team_id_map"],
            campos_obrigatorios=campos_obrigatorios,
            email_to_name_map=app_state["email_to_name_map"]
        )
        
        app_state["processed_users"] = novos
        
        return {
            "status": "success", 
            "count": len(novos),
            "users": novos,
            "warnings": {
                "nao_encontrados": list(nao_encontrados),
                "times_sem_id": list(times_sem_id)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/teams")
async def get_teams():
    """Retorna a lista de times disponíveis."""
    if not app_state["teams"]:
        return []
    return [{"name": t.get("name"), "id": t.get("id")} for t in app_state["teams"]]

@app.post("/api/users/update/{user_index}")
async def update_user(user_index: int, user_data: dict):
    """Atualiza um usuário específico na lista."""
    try:
        if user_index < 0 or user_index >= len(app_state["processed_users"]):
            raise HTTPException(status_code=404, detail="Usuário não encontrado.")
        
        # Atualiza os campos
        app_state["processed_users"][user_index].update(user_data)
        return {"status": "success", "message": "Usuário atualizado."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/users/set_all_teams")
async def set_all_teams(team_name: str = Form(...)):
    """Define um time específico para todos os usuários."""
    if not app_state["processed_users"]:
        raise HTTPException(status_code=400, detail="Nenhum usuário para atualizar.")
    
    try:
        count = 0
        for user in app_state["processed_users"]:
            # Reseta times atuais
            for team in user.get('teams', []):
                team['value'] = 0
            
            # Define o novo time
            found = False
            for team in user.get('teams', []):
                if team['name'] == team_name:
                    team['value'] = 1
                    found = True
                    break
            
            # Se o time não existir na lista do usuário (template), adiciona (se possível)
            # Mas aqui estamos limitados ao template. No desktop a lógica era similar.
            if found:
                count += 1
                
        return {"status": "success", "message": f"Time '{team_name}' definido para {count} usuários."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/users/add")
async def add_user(user_data: dict):
    """Adiciona um usuário manualmente."""
    if not app_state["template"]:
        raise HTTPException(status_code=400, detail="Configurações não carregadas.")
    
    try:
        novo_usuario = copy.deepcopy(app_state["template"])
        # Mescla os dados recebidos
        novo_usuario.update(user_data)
        # Garante flags
        novo_usuario['is_new'] = True
        app_state["processed_users"].append(novo_usuario)
        return {"status": "success", "message": "Usuário adicionado."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/export/json")
async def export_json():
    """Exporta a lista atual como JSON."""
    if not app_state["processed_users"]:
        raise HTTPException(status_code=400, detail="Nenhum dado para exportar.")
    
    try:
        dados_limpos = [user.copy() for user in app_state["processed_users"]]
        for user in dados_limpos:
            user.pop('is_new', None)
            
        json_str = json.dumps(dados_limpos, indent=4, ensure_ascii=False)
        return StreamingResponse(
            io.BytesIO(json_str.encode('utf-8')),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=dados_finais.json"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/export/csv")
async def export_csv():
    """Gera o CSV a partir dos usuários processados."""
    if not app_state["processed_users"]:
        raise HTTPException(status_code=400, detail="Nenhum usuário processado para exportar.")
    
    try:
        # Lógica idêntica ao salvar_arquivo_csv do main_window.py
        json_key_map = {
            'Email': 'email', 'New email': 'new_email', 'Agent ID': 'agent_number', 'First name': 'first_name',
            'Last name': 'last_name', 'Alias': 'alias', 'Status': 'status', 'Location': 'location',
            'Chat concurrency': 'max_chat_limit', 'Chat concurrency status': 'max_chat_limit_enabled',
            'Non-restricted international calling': 'unrestricted_international_calling',
            'External User': 'external_user', 'External SIP URI': 'ucaas_sip_uri',
            'UCaaS username': 'ucaas_user_name', 'Agent Extensions': 'extension_number',
            'Availability Filter Name': 'availability_filter',
            'Direct Inbound Number: 1': 'direct_inbound_number1', 'Direct Inbound Number: 2': 'direct_inbound_number2',
            'Direct Inbound Number: 3': 'direct_inbound_number3', 'Direct Inbound Number: 4': 'direct_inbound_number4',
            'Direct Inbound Number: 5': 'direct_inbound_number5'
        }
        
        final_headers = list(json_key_map.keys())
        role_headers = [f"Role: {role['name']}" for role in app_state["template"].get('roles', []) or []]
        team_headers = [f"Team: {team['name']}" for team in app_state["template"].get('teams', []) or []]
        final_headers.extend(role_headers); final_headers.extend(team_headers)
        
        dados_planos = []
        for user_data in app_state["processed_users"]:
            linha = {}
            for header, json_key in json_key_map.items():
                linha[header] = user_data.get(json_key, "")
            
            active_roles = {role['name'] for role in user_data.get('roles', []) or [] if role.get('value') == 1}
            for rh in role_headers:
                rn = rh.replace("Role: ", "")
                linha[rh] = 1 if rn in active_roles else 0
                
            active_teams = {team['name'] for team in user_data.get('teams', []) or [] if team.get('value') == 1}
            for th in team_headers:
                tn = th.replace("Team: ", "")
                linha[th] = 1 if tn in active_teams else 0
            dados_planos.append(linha)
            
        df = pd.DataFrame(dados_planos)
        df = df.reindex(columns=final_headers)
        
        stream = io.StringIO()
        df.to_csv(stream, index=False, sep=',', encoding='utf-8-sig')
        
        return StreamingResponse(
            iter([stream.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=export_ccaip.csv"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
async def root():
    """Serve a página principal."""
    from fastapi.responses import FileResponse
    return FileResponse("web/index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
