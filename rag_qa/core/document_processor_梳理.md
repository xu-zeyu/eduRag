# document_processor.py 层级梳理

> RAG 系统的文档处理模块：把各种格式的原始文件**加载**进来，再**分层切分**成带元数据的文本块，供下游向量化入库。核心是两个函数：一个负责加载，一个负责切分。

---

## 1. 导包

## 2. 用字典定义「文件类型 → 加载器」的对应关系

## 3. 定义函数 `load_documents_from_directory(directory_path)` —— 读取所有文档

- 3.1 初始化 `documents` 空列表，用于存储加载的文档
- 3.2 获取支持的文件扩展名集合（字典的 keys）
- 3.3 从目录名提取学科类别（去掉「_data」，如 `ai_data` → `ai`）
- 3.4 用 `os.walk` 递归遍历目录及子目录
  - 3.4.1 遍历当前目录下每个文件
    - 3.4.1.1 拼接文件完整路径
    - 3.4.1.2 取文件后缀并转小写
    - 3.4.1.3 判断后缀是否在支持集合中
      - **3.4.1.3.1 支持**：进入 `try` 异常保护
        - a. 从字典取出对应加载器类
        - b. 实例化加载器（`.txt` 额外传 `encoding="utf-8"`，其余只传路径）
        - c. 调用 `load()` 加载文档
        - d. 给每个文档打三个元数据：`source`（学科）、`file_path`（路径）、`timestamp`（时间戳）
        - e. 把结果追加进 `documents`
        - f. 记录成功日志
        - g. `except`：捕获异常，记录失败日志（不中断，继续下一个文件）
      - **3.4.1.3.2 不支持**：记录警告日志
- 3.5 返回 `documents`

## 	4. 定义函数 `process_documents(directory_path, 父块大小, 子块大小, 重叠)` —— 分层切分

- 4.1 调用 `load_documents_from_directory` 加载所有文档
- 4.2 记录加载的文档总数日志
- 4.3 初始化四个切分器
  - 4.3.1 普通父块切分器、普通子块切分器（`ChineseRecursiveTextSplitter`）
  - 4.3.2 Markdown 父块切分器、Markdown 子块切分器（`MarkdownTextSplitter`）
- 4.4 初始化 `child_chunks` 空列表，存所有子块
- 4.5 遍历每个文档（带索引 `i`）
  - 4.5.1 取该文档后缀，判断是否为 `.md`
  - 4.5.2 据此选用普通切分器还是 Markdown 切分器
  - 4.5.3 记录使用哪种切分器的日志
  - 4.5.4 用父块切分器把文档切成父块 `parent_docs`
  - 4.5.5 遍历每个父块（带索引 `j`）
    - a. 生成父块唯一 ID：`doc_{i}_parent_{j}`
    - b. 把 `parent_id` 写入父块元数据
    - c. 把父块全文写入元数据 `parent_content`
    - d. 用子块切分器把该父块切成子块 `sub_chunks`
    - e. 遍历每个子块（带索引 `k`）
      - 挂父块 ID（`parent_id`）
      - 挂父块全文（`parent_content`）
      - 生成子块唯一 ID：`{parent_id}_child_{k}`
      - 把子块追加进 `child_chunks`
- 4.6 记录子块总数日志
- 4.7 返回 `child_chunks`
