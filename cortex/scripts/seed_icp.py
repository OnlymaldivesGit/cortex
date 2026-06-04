"""Seed the default ICP config via the running Cortex API."""
import sys
import httpx

API_URL = "http://localhost:8000"

DEFAULT_ICP = {
    "customer_id": "default",
    "target_company_sizes": ["11-50", "51-200"],
    "target_roles": [
        "Head of AI",
        "ML Platform Engineer",
        "MLOps Engineer",
        "CTO",
    ],
    "target_tech_stack": [
        "PyTorch",
        "LangChain",
        "Pinecone",
        "Kubernetes",
        "AWS",
        "Hugging Face",
    ],
    "excluded_domains": [],
    "target_geos": ["US", "Europe"],
}


def seed() -> None:
    with httpx.Client(base_url=API_URL, timeout=10) as client:
        # Check if it already exists
        resp = client.get(f"/icp/{DEFAULT_ICP['customer_id']}")
        if resp.status_code == 200:
            print("ICP config already exists — updating…")
            r = client.put(f"/icp/{DEFAULT_ICP['customer_id']}", json=DEFAULT_ICP)
        else:
            print("Creating default ICP config…")
            r = client.post("/icp", json=DEFAULT_ICP)

        r.raise_for_status()
        data = r.json()
        print(f"✓ ICP config saved for customer_id='{data['customer_id']}'")
        print(f"  Sizes: {data['target_company_sizes']}")
        print(f"  Roles: {data['target_roles']}")
        print(f"  Tech:  {data['target_tech_stack']}")
        print(f"  Geos:  {data['target_geos']}")


if __name__ == "__main__":
    try:
        seed()
    except httpx.ConnectError:
        print("ERROR: Could not connect to API at", API_URL)
        print("Make sure the API is running: uvicorn api.main:app --port 8000")
        sys.exit(1)
    except httpx.HTTPStatusError as e:
        print(f"ERROR: {e.response.status_code} — {e.response.text}")
        sys.exit(1)
