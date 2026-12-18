from django.test import TestCase, RequestFactory
from django.contrib.auth import get_user_model
from core.models import SchoolConfig
from core.context_processors import school_settings

User = get_user_model()

class SchoolSettingsContextProcessorTest(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.school_config = SchoolConfig.objects.create(
            name="Test School",
            address="123 Test St",
            contact_email="test@example.com",
            school_type="PRIMARY"
        )

    def test_school_settings_context_processor(self):
        request = self.factory.get('/')
        context = school_settings(request)
        self.assertIn('school_config', context)
        self.assertEqual(context['school_config'], self.school_config)
