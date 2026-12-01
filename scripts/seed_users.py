from app.repository.users_repo import UserRepository
from app.services.users_service import hash_password

DEMO_PASSWORD = "demo1234"

DEMO_USERS= [
    {"name": "Demo", "last_name": "Customer", "email": "customer@demo.ca", "role": "customer", "address": "123 Demo St, Kelowna"},
    {"name": "Demo", "last_name": "Owner", "email": "owner@demo.ca", "role": "owner", "address": None},
    {"name": "Demo", "last_name": "Driver", "email": "driver@demo.ca", "role": "driver", "address": None},
    {"name": "Demo", "last_name": "Admin", "email": "admin@demo.ca", "role": "admin", "address": None},
]

def seed(repository: UserRepository)-> list[str]:
    created = []
    for user in DEMO_USERS:
        if repository.get_by_email(user["email"]) is not None:
            continue
        repository.create({**user, "password_hash": hash_password(DEMO_PASSWORD), "is_active":True})
        created.append(user["email"])
    return created

if __name__=="__main__":
    created=seed(UserRepository())
    print(f"Created: {created}" if created else "Demo users already exist")
    