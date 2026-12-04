import uuid
from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivatePaymentStorage(FileSystemStorage):
    def __init__(self):
        super().__init__(location=settings.PRIVATE_MEDIA_ROOT, base_url=None)

    def url(self, name):
        raise ValueError("Los comprobantes solo se sirven mediante la API autenticada.")


def payment_proof_path(instance, filename):
    return f"commission_proofs/{instance.pk}/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"
