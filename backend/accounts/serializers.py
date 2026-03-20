from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed


User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "is_active", "is_superuser", "date_joined"]
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True, min_length=8)

    def validate_email(self, value):
        normalized = User.objects.normalize_email(value).lower()
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return normalized

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        email = validated_data["email"]
        password = validated_data["password"]
        return User.objects.create_user(email=email, password=password)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        print(f"🔍 LoginSerializer: Starting validation with attrs: {attrs}")
        email = User.objects.normalize_email(attrs["email"]).lower()
        password = attrs["password"]
        request = self.context.get("request")
        
        print(f"🔍 LoginSerializer: Normalized email: {email}")
        print(f"🔍 LoginSerializer: Password: {'*' * len(password) if password else 'empty'}")

        user = authenticate(request=request, email=email, password=password)
        print(f"🔍 LoginSerializer: Authentication result: {user}")
        
        if not user:
            print(f"❌ LoginSerializer: Authentication failed - user not found")
            raise AuthenticationFailed("Invalid email or password.")
        if not user.is_active:
            print(f"❌ LoginSerializer: Authentication failed - user inactive: {user.email}")
            raise AuthenticationFailed("This account is disabled.")

        print(f"✅ LoginSerializer: Authentication successful for user: {user.email} (ID: {user.id})")
        attrs["user"] = user
        return attrs


class UserAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "is_active", "is_staff", "is_superuser", "date_joined", "last_login"]
        read_only_fields = ["id", "email", "date_joined", "last_login"]


class UserAdminUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "is_active", "is_staff", "is_superuser"]
