from django.conf import settings
from django.db import models


class SsoIdentity(models.Model):
    """
    Links a Horilla user to their Microsoft Entra object ID (``oid``).

    The oid is immutable for an Entra account, unlike its e-mail/UPN, so once a
    user is linked, sign-in matches on (tenant, oid) and e-mail changes no
    longer break or hijack the mapping.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sso_identity",
    )
    tenant_id = models.CharField(max_length=64)
    oid = models.CharField(max_length=64)
    email_at_link = models.CharField(max_length=254, blank=True, default="")
    linked_at = models.DateTimeField(auto_now_add=True)
    last_login_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tenant_id", "oid"], name="sso_identity_unique_tenant_oid"
            )
        ]

    def __str__(self):
        return f"{self.user_id} <-> {self.oid}"
