from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.repository.orders_repo import OrderRepository
from app.repository.restaurant_repo import RestaurantRepository
from app.repository.users_repo import UserRepository
from app.schema.users_schema import UserPublic
from app.services.orders_service import OrderService
from app.services.restaurant_service import RestaurantService
from app.services.users_service import UserService

user_repo = UserRepository()
user_service = UserService(user_repo)

order_service = OrderService(OrderRepository())
restaurant_repo = RestaurantRepository()
restaurant_service = RestaurantService(restaurant_repo)


def get_order_service() -> OrderService:
    return order_service


def get_restaurant_service() -> RestaurantService:
    return restaurant_service

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> UserPublic:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return user_service.get_user_by_token(credentials.credentials)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        )

def get_bearer_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> str:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"}
        )
    return credentials.credentials


def require_role(*roles: str):
    def checker(user: UserPublic = Depends(get_current_user)) -> UserPublic:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not allowed for this role",
            )
        return user
    return checker