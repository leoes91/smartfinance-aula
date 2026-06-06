# Aula 12 - Lotes de importacao

> Parte da documentação por aulas do projeto SmartFinance AI.

### Objetivo

Rastrear cada importacao e permitir desfazer uma importacao inteira.

### Arquivos envolvidos

- `core/models.py`
- `core/views.py`
- `core/urls.py`
- `core/templates/core/listar_importacoes.html`
- `core/templates/core/excluir_importacao.html`

### O que esta etapa entregou

- Campos lote_importacao, origem_importacao e importado_em
- Historico de importacoes
- Exclusao de lote importado

### Como validar

```powershell
python manage.py makemigrations
```

```powershell
python manage.py migrate
```

```powershell
python manage.py check
```

---
