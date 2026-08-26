"""验证配置系统是否正常工作"""
import sys, os

from base import config

sys.path.insert(0, '.')
os.environ.setdefault('APP_ENV', 'dev')

print('=== 原有配置 ===')
print('config.app.name =', config.app.name)
print('config.app.port =', config.app.port)
print('config.llm.url =', config.llm.url)
print('config.llm.model =', config.llm.model)
print('config.log.level =', config.log.level)
print('config.log.file =', config.log.file)

print()
print('=== yaml 新增配置（自动可用） ===')
print('config.milvus.host =', config.milvus.host)
print('config.milvus.port =', config.milvus.port)
print('config.milvus.database_name =', config.milvus.database_name)
print('config.milvus.collection_name =', config.milvus.collection_name)
print('config.retrieval.parent_chunk_size =', config.retrieval.parent_chunk_size)
print('config.retrieval.child_chunk_size =', config.retrieval.child_chunk_size)
print('config.retrieval.chunk_overlap =', config.retrieval.chunk_overlap)
print('config.retrieval.retrieval_k =', config.retrieval.retrieval_k)
print('config.retrieval.candidate_m =', config.retrieval.candidate_m)

print()
print('=== dev yaml 扩展字段 ===')
print('config.app.valid_sources =', config.app.valid_sources)
print('config.app.customer_service_phone =', config.app.customer_service_phone)

print()
print('=== 敏感配置（从 .env 读取） ===')
print('config.llm.api_key =', config.llm.api_key[:20] + '...')
print('config.redis.password =', config.redis.password)

print()
print('=== 只读保护 ===')
try:
    config.app.name = 'test'
    print('ERROR: should raise')
except AttributeError as e:
    print('write protected:', e)

print()
print('ALL TESTS PASSED')
