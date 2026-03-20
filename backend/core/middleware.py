import json
from django.conf import settings
from utilities.models import AuditLog

SENSITIVE_FIELDS = {'password', 'password_confirm', 'token', 'refresh', 'access', 'secret', 'api_key'}


class AuditLogMiddleware:
    """
    Middleware that logs write operations (POST/PUT/PATCH/DELETE) to AuditLog.
    Does not log GET requests or sensitive authentication data.
    """

    WRITE_METHODS = {'POST', 'PUT', 'PATCH', 'DELETE'}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        
        if request.method in self.WRITE_METHODS:
            self._log_request(request, response)
        
        return response

    def _log_request(self, request, response):
        try:
            user = getattr(request, 'user', None)
            user_id = user if user and user.is_authenticated else None
            
            action = self._derive_action(request)
            target_type, target_id = self._derive_target(request)
            details = self._build_details(request, response)
            ip_address = self._get_client_ip(request)
            
            AuditLog.objects.create(
                user=user_id,
                action=action,
                target_type=target_type,
                target_id=target_id,
                details=details,
                ip_address=ip_address
            )
        except Exception:
            pass

    def _derive_action(self, request):
        method = request.method.lower()
        path = request.path.strip('/').replace('/', '_') or 'root'
        return f"{method}_{path}"

    def _derive_target(self, request):
        path_parts = [p for p in request.path.split('/') if p]
        
        if not path_parts:
            return 'Unknown', ''
        
        if path_parts[0] == 'api':
            path_parts = path_parts[1:]
        
        if not path_parts:
            return 'API', ''
        
        if path_parts[0].startswith('v') and path_parts[0][1:].isdigit():
            path_parts = path_parts[1:]
        
        if not path_parts:
            return 'API', ''
        
        target_type = path_parts[0].capitalize()
        target_id = path_parts[1] if len(path_parts) > 1 else ''
        
        return target_type, target_id

    def _build_details(self, request, response):
        details = {
            'method': request.method,
            'path': request.path,
            'status_code': response.status_code,
            'query_params': dict(request.GET),
        }
        
        if hasattr(request, 'data'):
            request_data = dict(request.data) if hasattr(request.data, 'items') else {}
            details['request_body_keys'] = list(request_data.keys()) if request_data else []
        
        return details

    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR')
