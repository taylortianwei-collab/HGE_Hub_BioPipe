from utilities.models import AuditLog


class AuditMixin:
    """
    Mixin for DRF ViewSets that provides audit logging functionality.
    Can be used to add custom audit logging for specific actions.
    """
    
    def perform_create(self, serializer):
        instance = serializer.save()
        self._log_action('create', instance)
        return instance
    
    def perform_update(self, serializer):
        instance = serializer.save()
        self._log_action('update', instance)
        return instance
    
    def perform_destroy(self, instance):
        self._log_action('delete', instance)
        instance.delete()
    
    def _log_action(self, action, instance):
        request = self.request
        user = request.user if request.user.is_authenticated else None
        
        model_name = instance.__class__.__name__
        instance_id = str(getattr(instance, 'pk', getattr(instance, 'id', '')))
        
        AuditLog.objects.create(
            user=user,
            action=f"{action}_{model_name.lower()}",
            target_type=model_name,
            target_id=instance_id,
            details={
                'method': request.method,
                'path': request.path,
                'action': action,
            },
            ip_address=self._get_client_ip(request)
        )
    
    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR')
