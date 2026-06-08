# Django Project Tree

以下是 Django Web 端的预期目录结构。

这是规划结构，不代表这些文件现在已经全部存在。

```text
.
├── manage.py
├── README.md
├── .gitignore
├── photos/
├── data/
├── test/
│   └── unittest/
│       ├── test_views.py
│       ├── test_api.py
│       ├── test_index_tasks.py
│       ├── test_search.py
│       └── test_ollama_health.py
├── ai-engine/
│   ├── main.py
│   ├── config.yaml
│   ├── src/
│   └── test/
├── django_config_proj/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── web/
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── api.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── photo_service.py
│   │   ├── search_service.py
│   │   ├── index_task_service.py
│   │   └── ai_engine_bridge.py
│   ├── templates/
│   │   └── web/
│   │       ├── base.html
│   │       ├── index.html
│   │       ├── components/
│   │       │   ├── photo_card.html
│   │       │   ├── photo_preview_modal.html
│   │       │   ├── search_result_card.html
│   │       │   └── build_progress.html
│   ├── static/
│   │   └── web/
│   │       ├── css/
│   │       │   ├── base.css
│   │       │   ├── gallery.css
│   │       │   └── search.css
│   │       ├── js/
│   │       │   ├── gallery.js
│   │       │   ├── modal.js
│   │       │   ├── search.js
│   │       │   └── index_build.js
│   │       └── images/
├── django_prd.md
├── django_project_tree.md
└── db.sqlite3
```

## 目录说明

- `manage.py`
  - Django 管理入口
- `test/unittest/`
  - Django/Web 层单元测试目录
- `django_config_proj/`
  - Django 项目配置
- `web/`
  - 业务 app
- `web/api.py`
  - Django Ninja API
- `web/services/`
  - 页面和 API 共用的业务服务层
- `web/templates/web/`
  - HTML 模板
- `web/static/web/css/`
  - CSS 文件
- `web/static/web/js/`
  - JS 文件
- `web/templates/web/components/photo_preview_modal.html`
  - 图片放大预览与详情弹窗
- `web/static/web/js/index_build.js`
  - 构建索引进度、当前进度值与 ETA 更新逻辑
- `README.md`
  - 整个 GitHub repo 的总说明

## 关键约束

- 模板必须拆成 `html / css / js`
- 前端统一使用 Bootstrap 5
- 图片大图预览优先使用 Bootstrap 5 Modal
- 构建索引进度优先使用 Bootstrap 5 Progress
- 尽量使用现成套件，不自己手写脆弱的弹窗和进度组件
- 搜索与构建索引逻辑通过 Django Ninja API 暴露
- AI 引擎逻辑通过桥接层调用 `ai-engine/`
