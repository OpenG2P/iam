from unittest.mock import AsyncMock, MagicMock, patch


from iam_staff_api import app as staff_app
from iam_staff_api.app import IAM_STAFF_CSRF_EXCLUDED_PATHS, Initializer


def test_csrf_excluded_paths_cover_auth_and_user_access_routes():
    assert "/auth/callback" in IAM_STAFF_CSRF_EXCLUDED_PATHS
    assert "/identity-providers/get_provider_by_issuer" in IAM_STAFF_CSRF_EXCLUDED_PATHS
    assert "/user-access/staff_portal_applications" in IAM_STAFF_CSRF_EXCLUDED_PATHS
    assert "/user-access/get_permissions_for_roles" in IAM_STAFF_CSRF_EXCLUDED_PATHS


def test_initializer_initialize_registers_middleware_and_controllers():
    init = Initializer.__new__(Initializer)
    mock_app = MagicMock()

    with (
        patch("iam_staff_api.app.AuthInitializer.initialize"),
        patch("iam_staff_api.app.init_cache") as init_cache,
        patch("iam_staff_api.app.AuthController") as auth_controller,
        patch("iam_staff_api.app.UserAccessController") as access_controller,
        patch("iam_staff_api.app.IdentityProviderController") as idp_controller,
        patch("iam_staff_api.app.ApplicationsController") as applications_controller,
        patch("iam_staff_api.app.ApplicationAccessController") as application_access_controller,
        patch("iam_staff_api.app.LoginProvidersController") as login_providers_controller,
        patch("iam_staff_api.app.DataPolicyController") as data_policy_controller,
        patch("iam_staff_api.app.AccessController") as access_check_controller,
        patch("iam_staff_api.app.AgenciesController") as agencies_controller,
        patch("iam_staff_api.app.UsersController"),
        patch("iam_staff_api.app.ResolvePermissionMiddleware"),
        # Added only when the IAM API URL is configured: set it, so all four are added.
        patch.object(staff_app._config, "auth_provider_api_url", "https://iam.example.com"),
        patch("iam_staff_api.app.DataPolicyMiddleware"),
        patch("iam_staff_api.app.ValidateAndRefreshTokenMiddleware"),
        patch("iam_staff_api.app.CsrfMiddleware"),
        patch.object(Initializer, "return_app", return_value=mock_app),
    ):
        Initializer.initialize(init)

    assert mock_app.add_middleware.call_count == 4
    init_cache.assert_called_once()
    auth_controller.return_value.post_init.assert_called_once()
    access_controller.return_value.post_init.assert_called_once()
    idp_controller.return_value.post_init.assert_called_once()
    applications_controller.return_value.post_init.assert_called_once()
    application_access_controller.return_value.post_init.assert_called_once()
    login_providers_controller.return_value.post_init.assert_called_once()
    data_policy_controller.return_value.post_init.assert_called_once()
    access_check_controller.return_value.post_init.assert_called_once()
    agencies_controller.return_value.post_init.assert_called_once()


def test_initializer_migrate_database_runs_model_migrations_and_data_loader():
    import asyncio

    init = Initializer.__new__(Initializer)
    loader_run = AsyncMock()
    order = []

    login_migrate = AsyncMock()
    app_migrate = AsyncMock()
    permission_migrate = AsyncMock()
    role_migrate = AsyncMock()
    role_permission_migrate = AsyncMock()

    def _migrate_locked(step):
        # Stands in for the IAM migration lock: records that the whole step ran inside it.
        order.append("lock")
        asyncio.run(step())
        order.append("unlock")

    loader_run.side_effect = lambda: order.append("data loader")

    with (
        patch("iam_staff_api.app.AuthInitializer.migrate_database") as super_migrate,
        patch("iam_staff_api.app.LoginProvider.create_migrate", login_migrate),
        patch("iam_staff_api.app.DataPolicy.create_migrate") as data_policy_migrate,
        patch("iam_staff_api.app.Application.create_migrate", app_migrate),
        patch("iam_staff_api.app.ApplicationPermission.create_migrate", permission_migrate),
        patch("iam_staff_api.app.Role.create_migrate", role_migrate),
        patch("iam_staff_api.app.RolePermission.create_migrate", role_permission_migrate),
        patch("iam_staff_api.app.User.create_migrate", AsyncMock()),
        patch("iam_staff_api.app.DataLoader.run", loader_run),
        patch("iam_staff_api.app.migrate_locked", side_effect=_migrate_locked),
    ):
        Initializer.migrate_database(init, MagicMock())

    super_migrate.assert_called_once()
    login_migrate.assert_awaited_once()
    data_policy_migrate.assert_awaited_once()
    app_migrate.assert_awaited_once()
    permission_migrate.assert_awaited_once()
    role_migrate.assert_awaited_once()
    role_permission_migrate.assert_awaited_once()
    loader_run.assert_awaited_once()
    # Tables and seed data both inside the lock.
    assert order == ["lock", "data loader", "unlock"]
