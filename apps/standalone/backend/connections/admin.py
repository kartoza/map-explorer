from botocore.exceptions import BotoCoreError, ClientError
from django import forms
from django.contrib import admin, messages

from .models import S3Connection
from .s3 import client_for


class S3ConnectionForm(forms.ModelForm):
    secret_key = forms.CharField(
        required=False,
        widget=forms.PasswordInput(render_value=False),
        help_text="Leave blank when editing to keep the stored secret.",
    )

    class Meta:
        model = S3Connection
        fields = "__all__"

    def clean_secret_key(self):
        value = self.cleaned_data.get("secret_key")
        if value:
            return value
        if self.instance._state.adding:
            raise forms.ValidationError("This field is required.")
        return self.instance.secret_key


@admin.register(S3Connection)
class S3ConnectionAdmin(admin.ModelAdmin):
    form = S3ConnectionForm
    list_display = ("name", "bucket", "endpoint", "is_public", "updated_at")
    list_filter = ("is_public",)
    actions = ["test_connection"]

    @admin.action(description="Test connection")
    def test_connection(self, request, queryset):
        for conn in queryset:
            try:
                client_for(conn).list_objects_v2(Bucket=conn.bucket, MaxKeys=1)
            except ClientError as exc:
                error = exc.response.get("Error", {})
                detail = f"{error.get('Code', 'Error')}: {error.get('Message', '')}"
                self.message_user(request, f"{conn.name}: failed ({detail})", level=messages.ERROR)
            except BotoCoreError as exc:
                self.message_user(request, f"{conn.name}: failed ({exc})", level=messages.ERROR)
            else:
                self.message_user(request, f"{conn.name}: connection works.")
