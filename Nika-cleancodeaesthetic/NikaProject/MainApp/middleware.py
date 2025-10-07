from django.contrib.auth.models import Permission


class StaffAdminAccessMiddleware:
    """
    Middleware to grant staff users access to all admin features.
    This will make staff users behave like superusers in the admin area.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Only process for staff users accessing admin
        if request.path.startswith('/admin/') and request.user.is_authenticated:
            if request.user.is_staff and not request.user.is_superuser:
                # Give staff the same admin view as superusers
                request.user.is_admin = True

                # Clear permission cache to ensure it's checked on every request
                if hasattr(request.user, '_perm_cache'):
                    delattr(request.user, '_perm_cache')

        response = self.get_response(request)
        return response

    def has_permission(self, request, perm):
        """Always return True for staff users in admin area"""
        if request.path.startswith('/admin/') and request.user.is_staff:
            return True
        return None