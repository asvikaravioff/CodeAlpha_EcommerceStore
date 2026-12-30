const express = require("express");
const cookieParser = require("cookie-parser");
const bcrypt = require("bcryptjs");
const jwt = require("jsonwebtoken");
const { DatabaseSync } = require("node:sqlite");
const path = require("path");

const app = express();
const db = new DatabaseSync(path.join(__dirname, "store.db"));
const JWT_SECRET = process.env.JWT_SECRET || "change-this-secret-before-production";

db.exec(`
  PRAGMA foreign_keys = ON;
  CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'customer',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price INTEGER NOT NULL,
    old_price INTEGER NOT NULL,
    image TEXT NOT NULL,
    description TEXT NOT NULL
  );
  CREATE TABLE IF NOT EXISTS cart_items (
    user_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (user_id, product_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id)
  );
  CREATE TABLE IF NOT EXISTS wishlist_items (
    user_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    PRIMARY KEY (user_id, product_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id)
  );
  CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    address TEXT NOT NULL,
    payment TEXT NOT NULL,
    total INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
  );
  CREATE TABLE IF NOT EXISTS order_items (
    order_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    price INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id)
  );
`);

const seedProducts = [
  [1, "Wireless Headphones", "Electronics", 1499, 1999, "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=600", "High quality wireless headphones."],
  [2, "Smart Watch", "Electronics", 2499, 2999, "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=600", "Track fitness and stay connected."],
  [3, "Men Casual Shirt", "Fashion", 799, 999, "https://images.unsplash.com/photo-1598033129183-c4f50c736f10?w=600", "Comfortable casual shirt."],
  [4, "Women Handbag", "Fashion", 1299, 1699, "https://images.unsplash.com/photo-1584917865442-de89df76afd3?w=600", "Elegant everyday handbag."],
  [5, "Sports Shoes", "Fashion", 1899, 2499, "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600", "Comfortable running shoes."],
  [6, "Bluetooth Speaker", "Electronics", 999, 1299, "https://images.unsplash.com/photo-1608043152269-423dbba4e7e1?w=600", "Portable wireless speaker."],
  [7, "Laptop Stand", "Accessories", 699, 899, "https://images.unsplash.com/photo-1527864550417-7fd91fc51a46?w=600", "Ergonomic laptop stand."],
  [8, "Sunglasses", "Accessories", 599, 799, "https://images.unsplash.com/photo-1511499767150-a48a237f0083?w=600", "Stylish UV protection sunglasses."],
  [9, "Wall Clock", "Home", 899, 1199, "https://images.unsplash.com/photo-1563861826100-9cb868fdbe1c?w=600", "Modern wall clock."],
  [10, "Coffee Mug", "Home", 299, 399, "https://images.unsplash.com/photo-1514228742587-6b1558fcca3d?w=600", "Simple and stylish coffee mug."],
  [11, "Travel Backpack", "Fashion", 1199, 1499, "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=600", "Backpack for college and travel."],
  [12, "Decorative Plant", "Home", 499, 699, "https://images.unsplash.com/photo-1485955900006-10f4d324d411?w=600", "Decorative plant for your home."]
];

const insertProduct = db.prepare(`
  INSERT INTO products (id, name, category, price, old_price, image, description)
  VALUES (?, ?, ?, ?, ?, ?, ?)
  ON CONFLICT(id) DO UPDATE SET
    name=excluded.name,
    category=excluded.category,
    price=excluded.price,
    old_price=excluded.old_price,
    image=excluded.image,
    description=excluded.description
`);
for (const product of seedProducts) insertProduct.run(...product);

if (process.env.ADMIN_EMAIL && process.env.ADMIN_PASSWORD) {
  const adminEmail = process.env.ADMIN_EMAIL.trim().toLowerCase();
  const existingAdmin = db.prepare("SELECT id FROM users WHERE email = ?").get(adminEmail);
  if (!existingAdmin) {
    db.prepare("INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')")
      .run("Store Admin", adminEmail, bcrypt.hashSync(process.env.ADMIN_PASSWORD, 12));
  }
}

app.use(express.json());
app.use(cookieParser());

function auth(req, res, next) {
  const token = req.cookies.token;
  if (!token) return res.status(401).json({ error: "Please sign in" });
  try {
    req.user = jwt.verify(token, JWT_SECRET);
    next();
  } catch {
    res.status(401).json({ error: "Session expired" });
  }
}

function admin(req, res, next) {
  if (req.user.role !== "admin") return res.status(403).json({ error: "Admin access required" });
  next();
}

function setSession(res, user) {
  const token = jwt.sign({ id: user.id, email: user.email, role: user.role }, JWT_SECRET, { expiresIn: "7d" });
  res.cookie("token", token, { httpOnly: true, sameSite: "lax", secure: process.env.NODE_ENV === "production", maxAge: 7 * 24 * 60 * 60 * 1000 });
}

app.post("/api/auth/register", (req, res) => {
  const name = String(req.body.name || "").trim();
  const email = String(req.body.email || "").trim().toLowerCase();
  const password = String(req.body.password || "");
  if (!name || !email || password.length < 8) return res.status(400).json({ error: "Name and a valid email are required; password must be at least 8 characters" });
  const existing = db.prepare("SELECT id FROM users WHERE email = ?").get(email);
  if (existing) return res.status(409).json({ error: "An account with this email already exists" });
  const result = db.prepare("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)").run(name, email, bcrypt.hashSync(password, 12));
  const user = { id: Number(result.lastInsertRowid), name, email, role: "customer" };
  setSession(res, user);
  res.status(201).json({ user });
});

app.post("/api/auth/login", (req, res) => {
  const email = String(req.body.email || "").trim().toLowerCase();
  const password = String(req.body.password || "");
  const user = db.prepare("SELECT * FROM users WHERE email = ?").get(email);
  if (!user || !bcrypt.compareSync(password, user.password_hash)) return res.status(401).json({ error: "Invalid email or password" });
  setSession(res, user);
  res.json({ user: { id: user.id, name: user.name, email: user.email, role: user.role } });
});

app.post("/api/auth/logout", (req, res) => {
  res.clearCookie("token");
  res.json({ ok: true });
});

app.get("/api/auth/me", auth, (req, res) => {
  const user = db.prepare("SELECT id, name, email, role FROM users WHERE id = ?").get(req.user.id);
  res.json({ user });
});

app.get("/api/products", (req, res) => {
  res.json(db.prepare("SELECT id, name, category, price, old_price AS oldPrice, image, description FROM products ORDER BY id").all());
});

app.get("/api/cart", auth, (req, res) => {
  res.json(db.prepare("SELECT c.product_id AS id, c.quantity, p.name, p.price, p.image FROM cart_items c JOIN products p ON p.id = c.product_id WHERE c.user_id = ?").all(req.user.id));
});

app.put("/api/cart/:productId", auth, (req, res) => {
  const productId = Number(req.params.productId);
  const quantity = Number(req.body.quantity);
  if (!Number.isInteger(quantity) || quantity < 1) return res.status(400).json({ error: "Quantity must be at least 1" });
  if (!db.prepare("SELECT id FROM products WHERE id = ?").get(productId)) return res.status(404).json({ error: "Product not found" });
  db.prepare("INSERT INTO cart_items (user_id, product_id, quantity) VALUES (?, ?, ?) ON CONFLICT(user_id, product_id) DO UPDATE SET quantity = excluded.quantity").run(req.user.id, productId, quantity);
  res.json({ ok: true });
});

app.delete("/api/cart/:productId", auth, (req, res) => {
  db.prepare("DELETE FROM cart_items WHERE user_id = ? AND product_id = ?").run(req.user.id, Number(req.params.productId));
  res.json({ ok: true });
});

app.get("/api/wishlist", auth, (req, res) => {
  res.json(db.prepare("SELECT p.id, p.name, p.price, p.image FROM wishlist_items w JOIN products p ON p.id = w.product_id WHERE w.user_id = ?").all(req.user.id));
});

app.put("/api/wishlist/:productId", auth, (req, res) => {
  db.prepare("INSERT OR IGNORE INTO wishlist_items (user_id, product_id) VALUES (?, ?)").run(req.user.id, Number(req.params.productId));
  res.json({ ok: true });
});

app.delete("/api/wishlist/:productId", auth, (req, res) => {
  db.prepare("DELETE FROM wishlist_items WHERE user_id = ? AND product_id = ?").run(req.user.id, Number(req.params.productId));
  res.json({ ok: true });
});

app.post("/api/orders", auth, (req, res) => {
  const cart = db.prepare("SELECT c.product_id, c.quantity, p.price FROM cart_items c JOIN products p ON p.id = c.product_id WHERE c.user_id = ?").all(req.user.id);
  if (!cart.length) return res.status(400).json({ error: "Cart is empty" });
  const name = String(req.body.name || "").trim();
  const email = String(req.body.email || "").trim();
  const phone = String(req.body.phone || "").trim();
  const address = String(req.body.address || "").trim();
  const payment = String(req.body.payment || "").trim();
  if (!name || !email || !phone || !address || !payment) return res.status(400).json({ error: "All checkout fields are required" });
  const total = cart.reduce((sum, item) => sum + item.price * item.quantity, 0);
  const result = db.prepare("INSERT INTO orders (user_id, name, email, phone, address, payment, total) VALUES (?, ?, ?, ?, ?, ?, ?)").run(req.user.id, name, email, phone, address, payment, total);
  const orderId = Number(result.lastInsertRowid);
  const insertItem = db.prepare("INSERT INTO order_items (order_id, product_id, quantity, price) VALUES (?, ?, ?, ?)");
  cart.forEach(item => insertItem.run(orderId, item.product_id, item.quantity, item.price));
  db.prepare("DELETE FROM cart_items WHERE user_id = ?").run(req.user.id);
  res.status(201).json({ orderId, total });
});

app.get("/api/orders", auth, (req, res) => {
  res.json(db.prepare("SELECT id, name, email, phone, address, payment, total, status, created_at FROM orders WHERE user_id = ? ORDER BY id DESC").all(req.user.id));
});

app.get("/api/admin/orders", auth, admin, (req, res) => {
  res.json(db.prepare("SELECT * FROM orders ORDER BY id DESC").all());
});

app.patch("/api/admin/orders/:id", auth, admin, (req, res) => {
  const status = String(req.body.status || "");
  if (!["pending", "processing", "shipped", "delivered", "cancelled"].includes(status)) return res.status(400).json({ error: "Invalid status" });
  db.prepare("UPDATE orders SET status = ? WHERE id = ?").run(status, Number(req.params.id));
  res.json({ ok: true });
});

app.post("/api/admin/products", auth, admin, (req, res) => {
  const p = req.body;
  const result = db.prepare("INSERT INTO products (name, category, price, old_price, image, description) VALUES (?, ?, ?, ?, ?, ?)").run(p.name, p.category, p.price, p.oldPrice, p.image, p.description);
  res.status(201).json({ id: Number(result.lastInsertRowid) });
});

app.patch("/api/admin/products/:id", auth, admin, (req, res) => {
  const p = req.body;
  db.prepare("UPDATE products SET name=?, category=?, price=?, old_price=?, image=?, description=? WHERE id=?").run(p.name, p.category, p.price, p.oldPrice, p.image, p.description, Number(req.params.id));
  res.json({ ok: true });
});

app.delete("/api/admin/products/:id", auth, admin, (req, res) => {
  db.prepare("DELETE FROM products WHERE id=?").run(Number(req.params.id));
  res.json({ ok: true });
});

app.use(express.static(__dirname));
app.get(/.*/, (req, res) => res.sendFile(path.join(__dirname, "index.html")));

app.listen(process.env.PORT || 3000, () => console.log(`VA Store running on http://localhost:${process.env.PORT || 3000}`));
