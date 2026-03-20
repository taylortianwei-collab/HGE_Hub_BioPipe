import factory
from factory.django import DjangoModelFactory
from accounts.models import CustomUser


class CustomUserFactory(DjangoModelFactory):
    """Factory for creating CustomUser instances for testing."""
    
    class Meta:
        model = CustomUser
    
    email = factory.Sequence(lambda n: f"user{n}@example.com")
    first_name = factory.Faker('first_name')
    last_name = factory.Faker('last_name')
    is_active = True
    is_staff = False
    is_superuser = False
    
    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        """Override to use create_user method for proper password hashing."""
        password = kwargs.pop('password', 'testpassword123')
        manager = cls._get_manager(model_class)
        return manager.create_user(*args, password=password, **kwargs)


class SuperUserFactory(DjangoModelFactory):
    """Factory for creating superuser instances for testing."""
    
    class Meta:
        model = CustomUser
    
    email = factory.Sequence(lambda n: f"admin{n}@example.com")
    first_name = 'Admin'
    last_name = 'User'
    is_active = True
    is_staff = True
    is_superuser = True
    
    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        """Override to use create_superuser method for proper password hashing."""
        password = kwargs.pop('password', 'adminpassword123')
        manager = cls._get_manager(model_class)
        return manager.create_superuser(*args, password=password, **kwargs)
