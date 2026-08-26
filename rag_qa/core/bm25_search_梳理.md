# bm25_search.py 层级梳理

> FAQ 检索模块：用 **BM25 算法**把用户问题和知识库里的标准问题做相似度匹配，命中就返回对应答案。配合 **Redis 缓存**（先查缓存）和 **MySQL 兜底**（缓存没有再查库）；匹配不上则返回信号，交给下游走 RAG。

---

## 1. 导包

## 2. 定义类 `BM25Search`

### 2.1 `__init__(self, mysql_client, redis_client)` —— 初始化

- 2.1.1 保存日志对象 
- 2.1.2 保存 MySQL 客户端
- 2.1.3 保存 Redis 客户端 
- 2.1.4 初始化 original_question `和tokenized_question（原始问题列表，只存问题不存答案）
- 2.1.5 初始化 M25 模型对象
- 2.1.6 调用 _load_data()，进行FAQ问题缓存到Redis

### 2.2 _load_data—— 加载问题数据、构建 BM25 模型

- 2.2.1 定义两个 Redis 键：原始问题 `qa_original_question`、问题分词 `qa_tokenized_question`
- 2.2.2 先尝试从 Redis 读取「原始问题」和「问题分词」缓存
- 2.2.3 判断缓存是否命中（两者有一个为空就算未命中）
  - **2.2.3.1 缓存未命中**：
    - a. 从 MySQL 取出所有问题（只有问题，没有答案）
    - b. 判断 MySQL 是否有数据 → 没有则记警告日志并 `return`（提前结束）
    - c. 把原始问题写入 Redis 缓存（`[q[0] for q in ...]` 取每行第一列）
    - d. 对每个问题分词，得到问题分词列表
    - e. 把问题分词写入 Redis 缓存
- 2.2.4 用问题分词列表初始化 BM25 模型：`self.bm25 = BM25Okapi(tokenized_question)`

### 2.3 `_softmax(self, scores)` —— 分数归一化（内部工具）

- 2.3.1 计算 `exp(scores - max(scores))`（减最大值防止数值溢出）
- 2.3.2 返回归一化结果 `exp_scores / exp_scores.sum()`（各分数转成 0~1、和为 1）

### 2.4 `search(self, question, threshold=0.85)` —— 核心查询方法

- 2.4.1 校验问题合法性：为空或非字符串 → 记错误日志，返回 `(None, False)`
- 2.4.2 先拿用户问题直接从 Redis 查答案
  - **2.4.2.1 Redis 命中**：记日志，返回 `(answer, False)`
  - **2.4.2.2 Redis 未命中**：进入 BM25 相似度匹配
    - a. 对用户问题分词
    - b. 用 BM25 算出用户问题与所有 FAQ 问题的相似度分数
    - c. 对分数做 softmax 归一化
    - d. 取最高分的索引 `best_index` 和最高分 `best_score`
    - e. 判断最高分是否低于阈值 `threshold`
      - **低于阈值**：说明没匹配上 FAQ，记日志，返回 `(answer, True)`（True = 需要走 RAG）
    - f. 高于阈值 → 用 `best_index` 取出对应的**原始标准问题** `original_q`
    - g. 用原始问题再查一次 Redis
      - **命中**：记日志，返回 `(answer, False)`
    - h. 仍没有 → 用原始问题从 MySQL 查答案
    - i. 把答案分别以「原始问题」和「用户问题」为键写回 Redis 缓存
    - j. 返回 `(answer, False)`

