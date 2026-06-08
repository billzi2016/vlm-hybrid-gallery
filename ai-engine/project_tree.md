# Project Tree

以下是基于 `PRD_smart_album.md` 的预期项目结构，用于说明后续“智能相册”实现时建议采用的目录布局。

这不是当前文件系统的完整现状，而是后续开发目标结构。

```text
.
├── .gitignore
├── photos/
├── data/
│   ├── photo_index.json
│   ├── summary_embeddings.h5
│   ├── summary_embeddings.faiss
│   └── faiss_id_map.json
└── ai-engine/
    ├── main.py
    ├── config.yaml
    ├── README.md
    ├── PRD_smart_album.md
    ├── project_tree.md
    ├── src/
    │   ├── scan_and_caption.py
    │   ├── build_embeddings.py
    │   ├── build_faiss_index.py
    │   ├── query_album.py
    │   ├── rerank.py
    │   ├── storage_json.py
    │   ├── storage_h5.py
    │   └── utils.py
    └── test/
        ├── ai_model_test/
        │   ├── README.md
        │   ├── test_vlm.py
        │   └── test_embedding.py
        └── unittest/
            ├── test_scan_and_caption.py
            ├── test_build_embeddings.py
            ├── test_build_faiss_index.py
            ├── test_query_album.py
            ├── test_rerank.py
            └── test_storage.py
```
