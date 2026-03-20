# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView as SimpleJWTTokenRefreshView

from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
    UserAdminSerializer,
    UserAdminUpdateSerializer,
)


User = get_user_model()


class UserPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        print(f"🔍 Django LoginView: Received login request")
        print(f"🔍 Django LoginView: Request data: {request.data}")
        print(f"🔍 Django LoginView: Request headers: {request.headers}")
        
        serializer = LoginSerializer(data=request.data, context={"request": request})
        print(f"🔍 Django LoginView: Created serializer")
        
        try:
            serializer.is_valid(raise_exception=True)
            print(f"✅ Django LoginView: Serializer validation passed")
            user = serializer.validated_data["user"]
            print(f"✅ Django LoginView: Authenticated user: {user.email} (ID: {user.id})")

            refresh = RefreshToken.for_user(user)
            print(f"✅ Django LoginView: Generated JWT tokens")
            
            response_data = {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            }
            print(f"✅ Django LoginView: Sending response: {response_data}")
            
            return Response(
                response_data,
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            print(f"❌ Django LoginView: Error during login: {str(e)}")
            print(f"❌ Django LoginView: Error type: {type(e)}")
            if hasattr(e, 'detail'):
                print(f"❌ Django LoginView: Error detail: {e.detail}")
            raise


class TokenRefreshView(SimpleJWTTokenRefreshView):
    permission_classes = [AllowAny]


class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)


class UserListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not request.user.is_superuser:
            return Response(
                {"detail": "Only superusers can list users."},
                status=status.HTTP_403_FORBIDDEN,
            )

        queryset = User.objects.all().order_by("-date_joined")

        is_active = request.query_params.get("is_active")
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() in ("true", "1", "yes"))

        search = request.query_params.get("search")
        if search:
            queryset = queryset.filter(email__icontains=search)

        paginator = UserPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)

        serializer = UserAdminSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class UserDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk: int):
        if not request.user.is_superuser:
            return Response(
                {"detail": "Only superusers can view user details."},
                status=status.HTTP_403_FORBIDDEN,
            )

        user = get_object_or_404(User, pk=pk)
        serializer = UserAdminSerializer(user)
        return Response(serializer.data)

    def put(self, request, pk: int):
        if not request.user.is_superuser:
            return Response(
                {"detail": "Only superusers can update users."},
                status=status.HTTP_403_FORBIDDEN,
            )

        user = get_object_or_404(User, pk=pk)
        serializer = UserAdminUpdateSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(UserAdminSerializer(user).data)


class UserToggleActiveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        if not request.user.is_superuser:
            return Response(
                {"detail": "Only superusers can toggle user active status."},
                status=status.HTTP_403_FORBIDDEN,
            )

        user = get_object_or_404(User, pk=pk)

        if user.pk == request.user.pk:
            return Response(
                {"detail": "Cannot deactivate your own account."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])

        return Response({
            "id": user.id,
            "email": user.email,
            "is_active": user.is_active,
        })
