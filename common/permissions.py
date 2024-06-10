from rest_framework.permissions import BasePermission
from rest_framework.permissions import IsAuthenticated

class AnonymousPermission(BasePermission):
    def has_permission(self, request, view):
        # Implement your custom permission logic here
        # You can access request object and perform any necessary checks

        auth_token = request.user
        auth_success = request.auth

        if auth_token and auth_success:
            # Check if the user has the necessary permissions based on the authentication
            # You can also access the stored cookie data using request.COOKIES dictionary

            # Return True if the user has permission, False otherwise
            return True

        return False  # Deny access if user or authentication is not available
    
class UserPermission(BasePermission):
    def has_permission(self, request, view):
        # Implement your custom permission logic here
        # You can access request object and perform any necessary checks

        auth_token = request.user
        auth_success = request.auth

        print(auth_token, auth_success)
        print('auth_success: ', auth_success)
        print('auth_token: ', auth_token)

        if auth_token and auth_success:
            # Check if the user has the necessary permissions based on the authentication
            # You can also access the stored cookie data using request.COOKIES dictionary

            # Return True if the user has permission, False otherwise
            return True

        return False  # Deny access if user or authentication is not available
    