"""Explicit formal-only adapter. One transport call, no internal retries."""
import os
from urllib.parse import urlsplit


def request(payload):
    import litellm
    url=os.environ['ORACLE_API_BASE']
    try:
        result=litellm.completion(**payload,api_base=url,api_key=os.environ['ORACLE_API_KEY'],num_retries=0)
    except (litellm.Timeout,litellm.APIConnectionError,litellm.RateLimitError,litellm.InternalServerError) as err:
        raise ConnectionError(type(err).__name__) from err
    usage=result.usage.model_dump() if getattr(result,'usage',None) else {}
    if usage.get('prompt_cache_hit_tokens') is None:
        usage['prompt_cache_hit_tokens']=(usage.get('prompt_tokens_details') or {}).get('cached_tokens')
    return dict(message=result.choices[0].message.model_dump(exclude_none=True),
        request_id=result.id,usage=usage,returned_model=result.model,
        endpoint=urlsplit(url).hostname,fingerprint=getattr(result,'system_fingerprint',None))
