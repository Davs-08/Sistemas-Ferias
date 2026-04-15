import pandas as pd
from datetime import datetime, timedelta

funcionarios= pd.read_excel("ferias.xslx", sheet_name = "Funcionarios")
funcionarios= pd.read_excel("ferias.xslx", sheet_name = "Solicitacoes de férias")

hoje= datetime.today()

funcionarios["pode_solicitar"] = funcionarios ["DATA_ADMISSAO"].apply(
    lambda x: (x + timedelta(days=365)) <= hoje
)

print(funcionarios)


from fastapi import FastAPI
import pandas as pd

app = FastAPI()

@app.post("/atualizar-status/{id}")
def atualizar_status(id: int, status: str):
    df = pd.read_excel("solicitacoes.xlsx")

    df.loc[df["id"] == id, "status"] = status

    df.to_excel("solicitacoes.xlsx", index=False)

    return {"msg": f"Status atualizado para {status}"}