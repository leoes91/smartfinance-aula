# Aula 13 - CRUD de categorias por usuario

> Parte da documentação por aulas do projeto SmartFinance AI.

### Objetivo

Permitir que cada usuario tenha suas proprias categorias.

### Arquivos envolvidos

- `core/models.py`
- `core/views.py`
- `core/urls.py`
- `core/templates/core/listar_categorias.html`
- `core/templates/core/nova_categoria.html`
- `core/templates/core/editar_categoria.html`
- `core/templates/core/excluir_categoria.html`

### O que esta etapa entregou

- Categorias por usuario
- Categorias de sistema
- Edicao e exclusao de categorias
- Permissoes para admin/root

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
