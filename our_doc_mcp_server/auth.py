"""Authentication middleware for enterprise deployment."""

import os
from typing import Optional
from fastapi import Header, HTTPException, Request
from loguru import logger


# 環境変数からトークンリストを読み込み
def get_valid_tokens() -> set:
    """Get valid tokens from environment."""
    tokens_str = os.getenv('MCP_AUTH_TOKENS', '')
    if not tokens_str:
        logger.warning('MCP_AUTH_TOKENS not set - authentication disabled')
        return set()
    return set(tokens_str.split(','))


def get_allowed_ips() -> set:
    """Get allowed IPs from environment."""
    ips_str = os.getenv('MCP_ALLOWED_IPS', '')
    if not ips_str:
        return set()
    return set(ips_str.split(','))


async def verify_token(
    authorization: Optional[str] = Header(None),
    request: Request = None,
) -> str:
    """Bearer Token認証.
    
    環境変数:
        MCP_AUTH_TOKENS: カンマ区切りのトークンリスト
        MCP_ALLOWED_IPS: カンマ区切りのIPアドレスリスト（オプション）
    
    Args:
        authorization: Authorizationヘッダー
        request: FastAPIリクエスト
    
    Returns:
        検証済みトークン
    
    Raises:
        HTTPException: 認証失敗時
    """
    valid_tokens = get_valid_tokens()
    allowed_ips = get_allowed_ips()
    
    # トークンが設定されていない場合は認証スキップ（開発用）
    if not valid_tokens:
        logger.warning('Authentication disabled - no tokens configured')
        return 'no-auth'
    
    # IP制限チェック
    if allowed_ips and request:
        client_ip = request.client.host
        if client_ip not in allowed_ips:
            logger.warning(f'Unauthorized IP: {client_ip}')
            raise HTTPException(status_code=403, detail='IP not allowed')
    
    # トークン検証
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail='Authorization header missing',
            headers={'WWW-Authenticate': 'Bearer'},
        )
    
    if not authorization.startswith('Bearer '):
        raise HTTPException(
            status_code=401,
            detail='Invalid authorization format. Use: Bearer <token>',
            headers={'WWW-Authenticate': 'Bearer'},
        )
    
    token = authorization.replace('Bearer ', '').strip()
    
    if token not in valid_tokens:
        logger.warning('Invalid token attempt')
        raise HTTPException(
            status_code=401,
            detail='Invalid token',
            headers={'WWW-Authenticate': 'Bearer'},
        )
    
    logger.debug('Authentication successful')
    return token
