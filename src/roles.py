from dataclasses import dataclass


@dataclass(frozen=True)
class Role:
    name: str
    title: str
    can_register: bool
    can_delete: bool
    can_manage_events: bool = False


ROLES = {
    "rzd_observer_role": Role(
        "rzd_observer_role", "Наблюдатель", False, False
    ),
    "rzd_registrar_role": Role(
        "rzd_registrar_role", "Регистратор", True, False
    ),
    "rzd_data_admin_role": Role(
        "rzd_data_admin_role", "Администратор данных", True, True, True
    ),
}

DEMO_ACCOUNTS = {
    "rzd_demo_observer": "rzd_observer_role",
    "rzd_demo_registrar": "rzd_registrar_role",
    "rzd_demo_admin": "rzd_data_admin_role",
}


def resolve_role(active_roles: str) -> Role:
    role_names = {
        value.strip().split("@", 1)[0].strip("`'")
        for value in active_roles.split(",")
    }
    matches = role_names.intersection(ROLES)
    if len(matches) != 1:
        raise ValueError(
            "Учетной записи необходимо назначить роль приложения."
        )
    return ROLES[matches.pop()]
