# SmartFinance AI - Atualização de Lógica Avançada

Esta atualização aplica no projeto os conceitos da apresentação:

- condicionais;
- loops;
- funções;
- modularização;
- motor lógico financeiro.

## O que será alterado

O script cria:

```text
core/services/finance_engine.py
core/services/__init__.py
exercicios/aula_logica_avancada_smartfinance.py
```

E ajusta:

```text
core/views.py
core/templates/core/dashboard.html
```

## O que muda no sistema

1. O cálculo financeiro passa a ter um motor centralizado.
2. O dashboard passa a mostrar status do caixa.
3. Uma despesa pode ser bloqueada se deixar o saldo negativo.
4. Foi criado um exercício Python puro para estudar a lógica da aula.

## Como aplicar

Copie `Aplicar_Atualizacao_Logica_Avancada.ps1` para a raiz do projeto e execute:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
Unblock-File .\Aplicar_Atualizacao_Logica_Avancada.ps1
.\Aplicar_Atualizacao_Logica_Avancada.ps1
```

Depois rode:

```powershell
python manage.py check
python manage.py runserver
```

## Teste

1. Cadastre uma receita de R$ 1.000,00.
2. Tente cadastrar uma despesa de R$ 1.500,00.
3. O sistema deve bloquear.
4. Cadastre uma despesa de R$ 500,00.
5. O sistema deve permitir.
6. Veja o status do caixa no Dashboard.
