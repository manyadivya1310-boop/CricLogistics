# CricLogistics

## Overview

CricLogistics is a cricket-themed warehouse monitoring dashboard that transforms warehouse operations into a live cricket match experience.

Key features include:
- Live order tracking
- Required Run Rate (RRR) calculation
- AI-generated cricket commentary using Ollama
- Real-time dashboard updates using Server-Sent Events (SSE)
- SQLite database for order history

---

## Tech Stack

- Python
- FastAPI
- Uvicorn
- SQLite
- SQLAlchemy
- HTML
- CSS
- JavaScript
- Ollama (Phi-3)

---

## Installation

### Clone the repository

```bash
git clone <repository-url>
```

### Navigate to the project

```bash
cd CricLogistics
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Install Ollama

Download Ollama from:

https://ollama.com

Pull the model:

```bash
ollama pull phi3
```

### Run the application

```bash
python -m uvicorn main:app --reload
```

Open:

```
http://127.0.0.1:8000
```

---

## Dataset

The project uses the included `orders.json` file.

---

## Features

- Cricket-themed logistics dashboard
- AI commentary generation
- Real-time updates
- Search orders
- Pause and resume simulation
- Order history tracking