# ruff: noqa: E402

from .config import Settings

_config = Settings.get_config()

from iam_core.helpers.migration_lock import migrate_locked
from iam_core.models import LoginProvider
from iam_core.user_auth.app import Initializer as AuthInitializer
from iam_core.user_auth.middleware import BeneficiaryAuthMiddleware

from .controllers.applications import ApplicationsController
from .controllers.auth_controller import AuthController


class Initializer(AuthInitializer):
    def initialize(self, **kwargs):
        super().initialize()

        self.return_app().add_middleware(BeneficiaryAuthMiddleware)

        AuthController().post_init()
        ApplicationsController().post_init()

    def migrate_database(self, args):
        super().migrate_database(args)

        async def migrate():
            await LoginProvider.create_migrate()

        # Under the IAM migration lock: the staff API creates the same table.
        migrate_locked(migrate)
