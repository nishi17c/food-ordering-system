# Food Ordering System — Flask + SQLite (Working Demo)

A minimal, working food ordering system implementing scenario-based models:
- Browse menu, add to cart
- Checkout to create an order
- Order tracking page
- Admin page to update order status (no auth; demo only)

## Quick Start

### 1) Create & activate a virtual environment
```bash
# macOS/Linux
python3 -m venv venv
source venv/bin/activate

# Windows (PowerShell)
python -m venv venv
venv\Scripts\Activate
```

### 2) Install dependencies
```bash
pip install -r requirements.txt
```

### 3) Run
```bash
python app.py
```
App runs on http://127.0.0.1:5000

The SQLite DB (`food.db`) is created automatically on first run and menu is seeded.

## Project Structure
```
food-ordering-system/
├─ app.py
├─ food.db           # auto-generated
├─ requirements.txt
├─ templates/
│  ├─ base.html
│  ├─ index.html
│  ├─ cart.html
│  ├─ order_status.html
│  └─ admin.html
└─ static/
   └─ styles.css
```

## Notes
- **Order States:** Created → Confirmed → Prepared → Dispatched → Delivered (or Cancelled)
- **Security:** Admin page has no authentication by design for demo simplicity.
- To reset: stop the app and delete `food.db`.
