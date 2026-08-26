# vector_store.py 层级梳理

> RAG 系统的向量存储与检索模块：把文档子块编码成**稠密向量和稀疏向量**并存入 Milvus；用户提问时进行**稠密检索 + 稀疏检索 + 加权融合**，再从子块回溯到父块，最后使用重排模型筛选出最相关的父块。核心流程是：**初始化模型与数据库 → 建集合 → 文档入库 → 混合检索 → 父块回溯 → 重排返回**。

---

## 1. 导包与工程路径配置

- 1.1 导入 `os` 和 `sys`
  - `os`：处理模型目录、工程路径
  - `sys`：修改 Python 模块搜索路径
- 1.2 导入 `md5`
  - 将文档正文转换为固定哈希值
  - 用作 Milvus 主键，实现重复文档幂等写入
- 1.3 导入 `torch`
  - 判断当前环境是否存在 CUDA GPU
- 1.4 导入 `BGEM3EmbeddingFunction`
  - 使用 BGE-M3 模型生成：
    - 稠密语义向量
    - 稀疏关键词向量
- 1.5 导入 Milvus 相关组件
  - `MilvusClient`：连接和操作 Milvus
  - `DataType`：定义集合字段类型
  - `AnnSearchRequest`：构造单路向量检索请求
  - `WeightedRanker`：融合稠密和稀疏检索结果
- 1.6 导入 `CrossEncoder`
  - 加载 BGE-Reranker
  - 对“问题—候选父块”进行精细相关性打分
- 1.7 导入 LangChain 的 `Document`
  - 统一表示文档正文和元数据
- 1.8 计算工程根目录 `project_path`
  - 从当前 `rag_qa/core/vector_store.py` 向上回退三级
- 1.9 将工程根目录插入 `sys.path`
  - 保证可以导入 `base.config` 和 `base.logger`
- 1.10 导入全局配置和日志对象
  - `config`：读取模型路径、Milvus 地址、召回数量等配置
  - `logger`：记录程序运行信息

---

## 2. 定义 `VectorStore` 类

> `VectorStore` 统一管理嵌入模型、重排模型、Milvus 集合、文档入库和混合检索。

---

## 3. `VectorStore.__init__()` —— 初始化向量存储模块

- 3.1 从配置中读取 Milvus 集合名称
  - 集合相当于关系数据库中的“表”
- 3.2 判断运行设备
  - 存在 CUDA GPU：使用 `cuda`
  - 否则：使用 `cpu`
- 3.3 加载 BGE-Reranker 模型
  - 模型目录为 `bge-reranker-large`
  - 用于对初步召回结果重新排序
- 3.4 加载 BGE-M3 嵌入模型
  - 模型目录为 `bge-m3`
  - 同时生成稠密向量和稀疏向量
  - GPU 环境开启 FP16
  - CPU 环境关闭 FP16
- 3.5 获取稠密向量维度
  - 从嵌入模型读取 `dense` 向量维度
  - 建立 Milvus 向量字段时使用
- 3.6 创建 Milvus 客户端
  - 根据配置拼接 Milvus 服务地址
  - 指定要连接的数据库名称
- 3.7 调用 `_create_or_load_collection()`
  - 集合不存在：创建集合和索引
  - 集合已存在：直接加载集合

---

## 4. `_create_or_load_collection()` —— 创建或加载 Milvus 集合

- 4.1 判断目标集合是否已经存在
- 4.2 如果集合不存在，则创建集合结构
  - 关闭自动生成主键 `auto_id`
  - 由程序使用 MD5 主动生成主键
  - 开启动态字段支持
- 4.3 定义集合字段
  - 4.3.1 `id`
    - 字符串类型
    - Milvus 主键
    - 保存文档正文的 MD5 哈希
  - 4.3.2 `text`
    - 保存用于检索的子块正文
  - 4.3.3 `dense_vector`
    - 保存 BGE-M3 生成的稠密语义向量
  - 4.3.4 `sparse_vector`
    - 保存 BGE-M3 生成的稀疏关键词向量
  - 4.3.5 `parent_id`
    - 保存子块所属父块的 ID
  - 4.3.6 `parent_content`
    - 保存完整父块正文
    - 子块召回后用于回溯父块
  - 4.3.7 `source`
    - 保存文档所属来源或学科
    - 检索时可以作为过滤条件
  - 4.3.8 `timestamp`
    - 保存文档处理时间
- 4.4 创建索引参数容器
- 4.5 为稠密向量建立 `IVF_FLAT` 索引
  - 相似度指标使用内积 `IP`
  - `nlist=128`：将向量空间划分为 128 个聚类区域
- 4.6 为稀疏向量建立倒排索引
  - 索引类型为 `SPARSE_INVERTED_INDEX`
  - 相似度指标使用内积 `IP`
  - 构建索引时丢弃部分低权重项
- 4.7 根据字段结构和索引参数正式创建集合
- 4.8 加载集合
  - 无论集合是新建还是原本已存在，都需要加载后才能检索

---

## 5. `add_documents(documents)` —— 文档向量化并写入 Milvus

- 5.1 从所有 `Document` 中提取子块正文
  - 将 `page_content` 组成文本列表
- 5.2 调用 BGE-M3 对整批文本编码
  - 一次生成：
    - `dense`：稠密向量
    - `sparse`：稀疏向量
  - 批量编码比逐条编码效率更高
- 5.3 初始化待写入 Milvus 的数据列表
- 5.4 遍历每个文档及其向量
  - 5.4.1 取出当前文档对应的稀疏向量行
  - 5.4.2 使用文档正文计算 MD5
    - 作为 Milvus 主键
    - 相同正文会得到相同 ID
  - 5.4.3 保存子块正文到 `text`
  - 5.4.4 保存当前文档的稠密向量
  - 5.4.5 将稀疏向量转换为字典
    - 只保存非零维度及其权重
    - 避免保存完整高维稀疏数组
  - 5.4.6 从文档元数据中读取父块 ID
  - 5.4.7 从文档元数据中读取父块全文
  - 5.4.8 读取 `source`
    - 不存在时使用 `"unknown"`
  - 5.4.9 读取 `timestamp`
    - 不存在时使用 `"unknown"`
- 5.5 判断待写入列表是否为空
- 5.6 使用 `upsert` 写入 Milvus
  - ID 不存在：插入新数据
  - ID 已存在：更新原有数据
  - 重复执行入库任务不会使同一正文重复增长

---

## 6. `hybrid_search_with_rerank(query, k=None, source_filter=None)` —— 混合检索与重排

- 6.1 确定初始召回数量 `k`
  - 调用时传入 `k`：使用传入值
  - 未传入：使用配置中的 `RETRIEVAL_K`
- 6.2 使用 `encode_queries()` 编码用户问题
  - 查询编码与文档编码使用不同接口
  - 同时生成查询的稠密向量和稀疏向量
- 6.3 取出查询对应的稀疏向量
- 6.4 构造可选的来源过滤表达式
  - 传入 `source_filter`：
    - 只检索指定学科或来源
  - 未传入：
    - 不进行来源过滤
- 6.5 构造稠密向量检索请求
  - 检索字段为 `dense_vector`
  - 相似度指标为内积 `IP`
  - `nprobe=10`：搜索 10 个聚类区域
  - 返回前 `k` 个结果
- 6.6 构造稀疏向量检索请求
  - 检索字段为 `sparse_vector`
  - 相似度指标为内积 `IP`
  - 返回前 `k` 个结果
- 6.7 调用 Milvus 混合检索
  - 同时提交稠密和稀疏两路请求
  - 使用 `WeightedRanker` 加权融合结果
  - 稠密检索权重为 `0.7`
  - 稀疏检索权重为 `1.0`
- 6.8 指定返回字段
  - 子块正文
  - 父块 ID
  - 父块全文
  - 来源
  - 时间戳
- 6.9 取出单个查询对应的检索结果
- 6.10 调用 `_doc_from_hit()`
  - 将每条 Milvus 命中结果转换为 LangChain `Document`
  - 此时得到的是子块文档
- 6.11 调用 `_get_unique_parent_docs()`
  - 根据子块中的 `parent_content` 回溯父块
  - 去除重复父块
- 6.12 判断父块候选数量
  - 少于两个：
    - 不执行重排
    - 直接返回前 `CANDIDATE_M` 个
- 6.13 构造重排模型输入
  - 每组输入为：
    - 用户问题
    - 一个候选父块全文
- 6.14 使用 BGE-Reranker 预测相关性分数
- 6.15 按重排分数从高到低排序
- 6.16 返回前 `CANDIDATE_M` 个父块
  - 作为后续 LLM 回答问题时的上下文

---

## 7. `_get_unique_parent_docs(sub_chunks)` —— 子块回溯父块并去重

- 7.1 初始化父块内容集合
  - 用于判断父块是否已经出现
- 7.2 初始化最终父块文档列表
- 7.3 遍历所有命中的子块
- 7.4 从子块元数据中读取 `parent_content`
  - 如果不存在，则退回使用子块自身正文
- 7.5 判断父块内容是否有效且尚未出现
- 7.6 创建新的父块 `Document`
  - `page_content` 使用父块全文
  - `metadata` 沿用子块元数据
- 7.7 将父块正文加入去重集合
- 7.8 返回去重后的父块列表

> 一个父块可能被切成多个子块。用户查询时可能同时命中同一个父块下的多个子块，因此需要回溯并去重，避免向重排模型和 LLM 重复传递相同父块。

---

## 8. `_doc_from_hit(hit)` —— 将 Milvus 命中结果转换为 Document

- 8.1 创建 LangChain `Document`
- 8.2 将 Milvus 中的 `text` 作为子块正文
- 8.3 将以下字段放入 `metadata`
  - `parent_id`
  - `parent_content`
  - `source`
  - `timestamp`
- 8.4 返回转换后的子块文档

---

## 9. `vector_store.py` 整体数据流

```text
document_processor.py 生成子块
        ↓
Document(
    page_content=子块正文,
    metadata={
        parent_id,
        parent_content,
        source,
        timestamp
    }
)
        ↓
add_documents()
        ↓
BGE-M3 批量编码
        ├── 稠密向量 dense
        └── 稀疏向量 sparse
        ↓
MD5 生成主键
        ↓
upsert 写入 Milvus
        ↓
用户提出问题 query
        ↓
encode_queries()
        ├── 查询稠密向量
        └── 查询稀疏向量
        ↓
Milvus 混合检索
        ├── 稠密语义检索
        └── 稀疏关键词检索
        ↓
WeightedRanker 加权融合
        ↓
返回命中的子块
        ↓
根据 parent_content 回溯父块
        ↓
父块去重
        ↓
BGE-Reranker 精细重排
        ↓
返回最相关的父块
        ↓
交给 LLM 生成答案
```

---

## 10. 模块核心设计思想

- 10.1 **子块用于检索**
  - 子块较短，语义更集中
  - 更容易准确匹配用户问题
- 10.2 **父块用于生成**
  - 父块内容更完整
  - 可以减少回答时上下文缺失
- 10.3 **稠密检索负责语义匹配**
  - 即使问题和文档用词不同，也可能匹配
- 10.4 **稀疏检索负责关键词匹配**
  - 对专有名词、代码名称和精确关键词更敏感
- 10.5 **混合检索兼顾语义和关键词**
  - 提高初始召回的覆盖率
- 10.6 **重排模型提高最终精度**
  - Milvus 负责快速召回
  - CrossEncoder 负责精细判断
- 10.7 **MD5 + upsert 实现幂等入库**
  - 相同正文对应相同主键
  - 重复运行不会产生多份完全相同的记录

---

## 11. 核心方法职责总结

```text
__init__
    初始化设备、模型和 Milvus 客户端

_create_or_load_collection
    创建集合字段和索引，或者加载已有集合

add_documents
    将子块编码并写入 Milvus

hybrid_search_with_rerank
    执行混合召回、父块回溯和重排

_get_unique_parent_docs
    把命中的多个子块恢复为不重复的父块

_doc_from_hit
    把 Milvus 返回的数据转换成 LangChain Document
```

---

## 12. 一句话总结

`vector_store.py` 的作用是：**将文档子块转换为稠密和稀疏向量存入 Milvus，并通过混合检索召回相关子块，再回溯、去重和重排父块，最终为大模型提供少量但高质量的完整上下文。**
