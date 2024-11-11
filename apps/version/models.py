# from django.db import models

# # Create your models here.

# class Version(models.Model):
#     DEVICE_PLATFORM_CHOICES = [
#         ("android", "Android"), ("ios", "iOS"),
#     ]

#     id = models.BigAutoField(primary_key=True, editable=False)
#     device_type = models.CharField(choices=DEVICE_PLATFORM_CHOICES, max_length=15)
#     app_version = models.CharField(max_length=10)
#     is_active = models.BooleanField(default=True)
#     created_on = models.DateTimeField(auto_now_add=True)
#     last_modified = models.DateTimeField(auto_now=True)

#     class Meta:
#         constraints = [
#             # field names that, taken together, must be unique
#             models.UniqueConstraint(fields=['device_type', 'app_version'], name='unique_device_app_versioning')
#         ]
#         app_label = 'version'

#     def __str__(self):
#         return f"[{self.device_type}]-v{self.app_version}"


# '''
# deviceType
# appVersion
# isActive

# PK : deviceType, version
# timestamp is required
# '''
