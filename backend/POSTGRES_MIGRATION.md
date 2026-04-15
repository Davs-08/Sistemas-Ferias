## Migracao para PostgreSQL via Navicat

### Arquivos

- `postgres_schema.sql`: cria tabelas, constraints, triggers e relacoes.
- `postgres_seed.sql`: popula o banco com os dados atuais vindos do Excel/JSON.
- `generate_postgres_seed.py`: regenera o `postgres_seed.sql` sempre que o Excel mudar.

### Ordem de execucao

1. Criar um banco vazio no PostgreSQL.
2. Abrir e executar `postgres_schema.sql`.
3. Abrir e executar `postgres_seed.sql`.

### Como regenerar a carga

No terminal do projeto:

```powershell
.\venv\Scripts\python.exe backend\generate_postgres_seed.py
```

### O que vai para o banco

- `departments`: gerencias/setores.
- `employees`: funcionarios.
- `roles`: perfis de permissao.
- `system_users`: usuarios do sistema.
- `user_roles`: ligacao entre usuario e perfil.
- `acquisition_periods`: periodos anuais por funcionario.
- `vacation_plans`: programacao anual.
- `vacation_requests`: solicitacoes.
- `request_approvals`: historico de aprovacao/reprovacao.
- `notifications`: avisos do sistema.
- `audit_logs`: reservado para trilha futura.

### Observacoes

- O sistema atual usa Excel e JSON como base. O PostgreSQL ainda nao esta conectado ao backend.
- Sempre que `ferias.xlsx` ou `admin_store.json` mudar, regenere o `postgres_seed.sql`.
- Depois da importacao, o proximo passo natural e adaptar o `backend/main.py` para ler/gravar no PostgreSQL em vez do Excel.
