from app.repository.users_repo import UserRepository
from app.services.users_service import verify_password
from scripts.seed_users import DEMO_PASSWORD, seed

#checks one acount per role is created with hashed password
def test_seed_creates_one_account_per_role(tmp_path):
    repo= UserRepository(tmp_path/ "users.json")
    created=seed(repo)
    users=repo.get_all()
    assert len(created)==4
    assert {user["role"]for user in users}=={"customer", "owner", "driver", "admin"}
    assert all(verify_password(DEMO_PASSWORD, user["password_hash"])for user in users)
    assert all("password" not in user for user in users)

#checks running the seed twice does not create duplicates
def test_seed_is_idempotent(tmp_path):
    repo=UserRepository(tmp_path / "users.json")
    seed(repo)
    assert seed(repo)==[]
    assert len(repo.get_all())==4