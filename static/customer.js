let customerToken = sessionStorage.getItem("customerToken") || "";
let customer = null;
let checkoutBusy = false;
let cartCheckoutId = null;
let pendingCheckoutId = null;

// All customer requests use the same bearer token and error handling.
async function customerRequest(path, method = "GET", data = null, authenticated = true) {
  const headers = {};
  if (authenticated) headers.Authorization = "Bearer " + customerToken;
  if (data !== null) headers["Content-Type"] = "application/json";
  const options = {method: method, headers: headers};
  if (data !== null) options.body = JSON.stringify(data);
  const response = await fetch(path, options);
  if (response.status === 204) return null;

  const rawText = await response.text();
  let result = null;
  if (rawText) {
    try {
      result = JSON.parse(rawText);
    } catch {
      if (!response.ok) {
        if (authenticated && response.status === 401) resetCustomer();
        const err = new Error(`Request failed (${response.status}).`);
        err.status = response.status;
        throw err;
      }
      throw new Error("Received an unexpected non-JSON response.");
    }
  }

  if (!response.ok) {
    if (authenticated && response.status === 401) resetCustomer();
    let message = result?.detail || `Request failed (${response.status}).`;
    if (Array.isArray(message)) message = message.map(error => error.msg).join("; ");
    const err = new Error(message);
    err.status = response.status;
    throw err;
  }
  return result;
}

function resetCustomer() {
  customerToken = "";
  customer = null;
  cartCheckoutId = null;
  pendingCheckoutId = null;
  refreshManagementControls();
  sessionStorage.removeItem("customerToken");
  document.getElementById("signInForms").hidden = false;
  document.getElementById("customerAccount").hidden = true;
  document.getElementById("customerShopping").hidden = true;
  document.getElementById("customerCart").replaceChildren();
  document.getElementById("customerOrders").replaceChildren();
  document.getElementById("orderConfirmation").replaceChildren();
  document.getElementById("cartTotal").textContent = "";
  document.getElementById("shoppingMessage").textContent = "";
  document.getElementById("accountStatus").textContent = "Please sign in.";
  document.getElementById("checkoutButton").disabled = true;
  document.getElementById("profileForm").reset();
}

function showCustomerProfile() {
  document.getElementById("signInForms").hidden = true;
  document.getElementById("customerAccount").hidden = false;
  document.getElementById("customerShopping").hidden = customer.role !== "customer";
  document.getElementById("profileName").value = customer.name;
  document.getElementById("profileLastName").value = customer.last_name;
  document.getElementById("profileEmail").value = customer.email;
  document.getElementById("deliveryAddress").value = customer.address || "";
  document.getElementById("accountStatus").textContent = "Signed in as " + customer.name + " (" + customer.role + ").";
  refreshManagementControls();
}

async function registerCustomer(event) {
  event.preventDefault();
  try {
    await customerRequest("/users", "POST", {
      name: document.getElementById("registerName").value.trim(),
      last_name: document.getElementById("registerLastName").value.trim(),
      email: document.getElementById("registerEmail").value.trim(),
      password: document.getElementById("registerPassword").value
    }, false);
    document.getElementById("registerForm").reset();
    document.getElementById("accountStatus").textContent = "Account created. Sign in to continue.";
  } catch (error) {
    document.getElementById("accountStatus").textContent = error.message;
  }
}

async function loginCustomer(event) {
  event.preventDefault();
  try {
    const result = await customerRequest("/auth/login", "POST", {
      email: document.getElementById("loginEmail").value.trim(),
      password: document.getElementById("loginPassword").value
    }, false);
    customerToken = result.access_token;
    sessionStorage.setItem("customerToken", customerToken);
    customer = result.user;
    document.getElementById("loginForm").reset();
    showCustomerProfile();
    if (customer.role === "customer") {
      await loadCustomerCart();
      await loadCustomerOrders();
    }
  } catch (error) {
    document.getElementById("accountStatus").textContent = error.message;
  }
}

async function saveCustomerProfile(event) {
  event.preventDefault();
  try {
    customer = await customerRequest("/users/me", "PUT", {
      name: document.getElementById("profileName").value.trim(),
      last_name: document.getElementById("profileLastName").value.trim(),
      email: document.getElementById("profileEmail").value.trim(),
      address: document.getElementById("deliveryAddress").value.trim()
    });
    showCustomerProfile();
    document.getElementById("accountStatus").textContent = "Profile and address saved.";
    if (customer.role === "customer") {
      await loadCustomerCart();
    }
  } catch (error) {
    document.getElementById("accountStatus").textContent = error.message;
  }
}

async function logoutCustomer() {
  try {
    await customerRequest("/auth/logout", "POST");
    resetCustomer();
    document.getElementById("accountStatus").textContent = "Signed out.";
  } catch (error) {
    document.getElementById("accountStatus").textContent = error.message;
  }
}

async function deactivateCustomer() {
  if (!confirm("Deactivate your account? You will no longer be able to sign in.")) return;
  try {
    await customerRequest("/users/me/deactivate", "POST");
    resetCustomer();
    document.getElementById("accountStatus").textContent = "Account deactivated.";
  } catch (error) {
    document.getElementById("accountStatus").textContent = error.message;
  }
}

function showCustomerCart(cart) {
  const container = document.getElementById("customerCart");
  container.replaceChildren();
  for (const item of cart.items) {
    const row = document.createElement("div");
    row.className = "card";
    const details = document.createElement("p");
    details.textContent = item.name + " — $" + Number(item.unit_price).toFixed(2) + " each; line total $" + Number(item.line_total).toFixed(2);
    const label = document.createElement("label");
    label.textContent = "Quantity: ";
    const quantity = document.createElement("input");
    quantity.type = "number";
    quantity.min = "1";
    quantity.step = "1";
    quantity.value = item.quantity;
    label.append(quantity);
    const update = document.createElement("button");
    update.textContent = "Update Quantity";
    update.onclick = () => updateCustomerQuantity(item.menu_item_id, quantity.value);
    const remove = document.createElement("button");
    remove.textContent = "Remove";
    remove.onclick = () => changeCustomerCart("/cart/items/" + item.menu_item_id, "DELETE");
    row.append(details, label, update, remove);
    container.append(row);
  }
  if (!cart.items.length) container.textContent = "Your cart is empty.";
  document.getElementById("cartTotal").textContent = "Backend total: $" + Number(cart.total).toFixed(2);
  cartCheckoutId = cart.checkout_id;
  document.getElementById("checkoutButton").disabled = checkoutBusy || (!pendingCheckoutId && (cart.items.length === 0 || !cartCheckoutId));
}

async function loadCustomerCart() {
  document.getElementById("checkoutButton").disabled = true;
  try {
    showCustomerCart(await customerRequest("/cart"));
  } catch (error) {
    document.getElementById("customerCart").textContent = "Cart could not be loaded. You can clear it and add items again.";
    document.getElementById("cartTotal").textContent = "";
    document.getElementById("shoppingMessage").textContent = error.message;
    document.getElementById("checkoutButton").disabled = checkoutBusy || !pendingCheckoutId;
  }
}

async function changeCustomerCart(path, method, data = null) {
  if (checkoutBusy) return;
  try {
    const cart = await customerRequest(path, method, data);
    showCustomerCart(cart);
    document.getElementById("shoppingMessage").textContent = "Cart updated.";
  } catch (error) {
    document.getElementById("shoppingMessage").textContent = error.message;
  }
}

async function addToCustomerCart(restaurantId, itemId) {
  if (!customer || customer.role !== "customer") {
    document.getElementById("accountStatus").textContent = "Sign in as a customer to add items.";
    return;
  }
  await changeCustomerCart("/cart/items", "POST", {
    restaurant_id: restaurantId, menu_item_id: itemId, quantity: 1
  });
}

async function updateCustomerQuantity(itemId, value) {
  const quantity = Number(value);
  if (!Number.isInteger(quantity) || quantity < 1) {
    document.getElementById("shoppingMessage").textContent = "Enter a positive whole-number quantity.";
    return;
  }
  await changeCustomerCart("/cart/items/" + itemId, "PATCH", {quantity: quantity});
}

async function clearCustomerCart() {
  await changeCustomerCart("/cart/items", "DELETE");
}

function appendOrder(container, order) {
  const card = document.createElement("div");
  card.className = "card";
  const title = document.createElement("h3");
  title.textContent = "Order #" + order.id + " — " + order.status;
  const details = document.createElement("p");
  const restaurantName = order.restaurant_name || ("Restaurant #" + order.restaurant_id);
  details.textContent = restaurantName + " | " + new Date(order.created_at).toLocaleString() + " | Total: $" + Number(order.total).toFixed(2);
  const address = document.createElement("p");
  address.textContent = "Delivery address: " + order.delivery_address;
  card.append(title, details, address);
  for (const item of order.items) {
    const line = document.createElement("p");
    line.textContent = item.quantity + " × " + item.name + " — $" + Number(item.line_total).toFixed(2);
    card.append(line);
  }
  container.append(card);
}

async function loadCustomerOrders() {
  const container = document.getElementById("customerOrders");
  try {
    const orders = await customerRequest("/orders");
    container.replaceChildren();
    orders.sort((a, b) => b.id - a.id);
    for (const order of orders) appendOrder(container, order);
    if (!orders.length) container.textContent = "No orders yet.";
  } catch (error) {
    container.textContent = error.message;
  }
}

async function checkoutCustomer() {
  if (checkoutBusy || !(pendingCheckoutId || cartCheckoutId)) return;
  pendingCheckoutId = pendingCheckoutId || cartCheckoutId;
  checkoutBusy = true;
  document.getElementById("checkoutButton").disabled = true;
  document.getElementById("shoppingMessage").textContent = "Placing your order...";
  try {
    const order = await customerRequest("/checkout?checkout_id=" + encodeURIComponent(pendingCheckoutId), "POST");
    pendingCheckoutId = null;
    const confirmation = document.getElementById("orderConfirmation");
    confirmation.replaceChildren();
    appendOrder(confirmation, order);
    document.getElementById("shoppingMessage").textContent = "Order placed successfully.";
    await loadCustomerOrders();
  } catch (error) {
    document.getElementById("shoppingMessage").textContent = error.message;
    if (!error.status || error.status >= 500) {
      await loadCustomerOrders();
    } else {
      pendingCheckoutId = null;
    }
  } finally {
    checkoutBusy = false;
    if (customerToken) await loadCustomerCart();
  }
}

async function restoreCustomer() {
  if (!customerToken) return;
  try {
    customer = await customerRequest("/users/me");
    showCustomerProfile();
    if (customer.role === "customer") {
      await loadCustomerCart();
      await loadCustomerOrders();
    }
  } catch (error) {
    resetCustomer();
    document.getElementById("accountStatus").textContent = error.message;
  }
}

restoreCustomer();


function managementHeaders() {
  return {"Content-Type": "application/json", "Authorization": "Bearer " + customerToken};
}

function canManageRestaurant(restaurant) {
  if (!customer || !restaurant) return false;
  if (customer.role === "admin") return true;
  return customer.role === "owner" && restaurant.owner_id === customer.id;
}

function refreshManagementControls() {
  document.getElementById("restaurantOrdersSection").hidden = !canManageRestaurant(currentRestaurant);
  if (!canManageRestaurant(currentRestaurant)) {
    closeEditMenuItem();
    document.getElementById("restaurantOrders").replaceChildren();
  }
  const isAdmin = customer && customer.role === "admin";
  const isManager = customer && (customer.role === "owner" || isAdmin);
  document.getElementById("createRestaurantSection").hidden = !isManager;
  for (const button of document.querySelectorAll("[data-management]")) {
    const ownsRestaurant = customer && customer.role === "owner" && Number(button.dataset.ownerId) === customer.id;
    button.hidden = !(isAdmin || ownsRestaurant);
  }
  document.getElementById("menuManagement").hidden = !canManageRestaurant(currentRestaurant);
  document.getElementById("assignOwnerForm").hidden = !(isAdmin && currentRestaurant);
  if (!canManageRestaurant(currentRestaurant)) toggleEditRestaurantBox(false);
  refreshReportControls();
}

async function showManagementError(response) {
  if (response.status === 401) resetCustomer();
  let detail = null;
  try {
    const error = await response.json();
    detail = error?.detail;
  } catch {
    detail = null;
  }
  document.getElementById("managementMessage").textContent =
    typeof detail === "string" ? detail : `Request failed (${response.status}).`;
}

async function loadRestaurantOrders() {
  const container = document.getElementById("restaurantOrders");
  container.replaceChildren();
  if (!canManageRestaurant(currentRestaurant)) return;
  const restaurantId = currentRestaurant.id;
  const token = customerToken;
  try {
    const orders = await customerRequest("/restaurants/" + restaurantId + "/orders");
    if (token !== customerToken || !canManageRestaurant(currentRestaurant) || currentRestaurant.id !== restaurantId) return;
    for (const order of orders) appendOrder(container, order);
    if (!orders.length) container.textContent = "No orders yet.";
  } catch (error) {
    if (token === customerToken && currentRestaurant && currentRestaurant.id === restaurantId) {
      container.textContent = error.message;
    }
  }
}

async function assignRestaurantOwner(event) {
  event.preventDefault();
  if (!currentRestaurant) return;
  const value = document.getElementById("assignOwnerId").value;
  const ownerId = value === "" ? null : Number(value);
  if (ownerId !== null && (!Number.isInteger(ownerId) || ownerId < 1)) {
    document.getElementById("managementMessage").textContent = "Enter a valid positive owner account ID.";
    return;
  }
  try {
    await customerRequest("/restaurants/" + currentRestaurant.id + "/owner", "PUT", {owner_id: ownerId});
    document.getElementById("managementMessage").textContent = "Restaurant owner saved.";
    await viewDetails(currentRestaurant.id);
    await loadRestaurants();
  } catch (error) {
    document.getElementById("managementMessage").textContent = error.message;
  }
}
