"""Bound the multipart body while receiving, before Starlette spools any parts."""
import tempfile
from fastapi.responses import JSONResponse
from .config import settings


class UploadBodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get('path', '')
        payment_upload = path.rstrip('/') == '/payment-reviews'
        if scope['type'] != 'http' or scope['method'] != 'POST' or not (path.endswith('/evidence') or payment_upload):
            return await self.app(scope, receive, send)
        # Permit bounded multipart metadata overhead, enforce exact file limit in API.
        maximum = (4_194_304 if payment_upload else settings().max_file_bytes) + 65536
        with tempfile.SpooledTemporaryFile(max_size=65536) as body:
            size = 0
            while True:
                message = await receive()
                if message['type'] == 'http.disconnect':
                    return
                data = message.get('body', b'')
                size += len(data)
                if size > maximum:
                    response = JSONResponse(status_code=413, content={'error': {
                        'code': 'body_too_large', 'message': 'Multipart body exceeds upload limit plus 64 KiB overhead'}})
                    return await response(scope, receive, send)
                body.write(data)
                if not message.get('more_body', False):
                    break
            body.seek(0)

            async def replay():
                data = body.read(65536)
                return {'type': 'http.request', 'body': data, 'more_body': body.tell() < size}

            await self.app(scope, replay, send)
