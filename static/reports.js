function refreshReportControls() {
  const isAdmin = customer && customer.role === "admin";
  document.getElementById("reportsSection").hidden = !isAdmin;
  if (!isAdmin) {
    document.getElementById("orderStatusCounts").replaceChildren();
    document.getElementById("reportsMessage").textContent = "";
    document.getElementById("restaurantRevenue").replaceChildren();
    document.getElementById("revenueMessage").textContent = "";
    document.getElementById("mostOrderedItems").replaceChildren();
    document.getElementById("popularItemsMessage").textContent = "";
  }
}

async function loadOrderCounts() {
  const container = document.getElementById("orderStatusCounts");
  container.replaceChildren();
  document.getElementById("reportsMessage").textContent = "Loading order counts...";
  try {
    const rows = await customerRequest("/reports/orders-by-status");
    if (!customer || customer.role !== "admin") return;
    for (const row of rows) {
      const line = document.createElement("p");
      line.textContent = row.status + ": " + row.count;
      container.append(line);
    }
    document.getElementById("reportsMessage").textContent = rows.length ? "Order counts loaded." : "No orders yet.";
  } catch (error) {
    document.getElementById("reportsMessage").textContent = error.message;
  }
}

async function loadRestaurantRevenue() {
  const container = document.getElementById("restaurantRevenue");
  container.replaceChildren();
  document.getElementById("revenueMessage").textContent = "Loading revenue...";
  try {
    const rows = await customerRequest("/reports/revenue-by-restaurant");
    if (!customer || customer.role !== "admin") return;
    for (const row of rows) {
      const line = document.createElement("p");
      const name = row.restaurant_name || "Restaurant";
      line.textContent = name + " (#" + row.restaurant_id + "): $" + Number(row.revenue).toFixed(2);
      container.append(line);
    }
    document.getElementById("revenueMessage").textContent = rows.length ? "Revenue loaded." : "No delivered orders yet.";
  } catch (error) {
    document.getElementById("revenueMessage").textContent = error.message;
  }
}

async function loadMostOrderedItems() {
  const container = document.getElementById("mostOrderedItems");
  container.replaceChildren();
  document.getElementById("popularItemsMessage").textContent = "Loading most-ordered items...";
  try {
    const rows = await customerRequest("/reports/most-ordered-items");
    if (!customer || customer.role !== "admin") return;
    for (const row of rows) {
      const line = document.createElement("p");
      line.textContent = row.name + " (restaurant #" + row.restaurant_id + ", item #" + row.menu_item_id + "): " + row.total_quantity + " ordered";
      container.append(line);
    }
    document.getElementById("popularItemsMessage").textContent = rows.length ? "Most-ordered items loaded." : "No delivered items yet.";
  } catch (error) {
    document.getElementById("popularItemsMessage").textContent = error.message;
  }
}
