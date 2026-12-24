# Loading instructions

Needs Python 3, git and PostgreSQL (tested on 16). Run from the project folder.

1. Install packages and build the Phase 2 data (not committed to the repository):

       pip install -r requirements.txt
       python scripts/get_data.py
       python scripts/run_notebook.py

2. Create an empty database:

       createdb -U postgres retail_intel

3. Set the connection. macOS or Linux:

       export PGHOST=localhost PGUSER=postgres PGPASSWORD=your_password

   Windows PowerShell:

       $env:PGHOST="localhost"; $env:PGUSER="postgres"; $env:PGPASSWORD="your_password"

4. Load, reconcile and validate:

       python scripts/load_postgres.py
       python scripts/reconcile.py
       python scripts/reconcile_revenue.py
       python scripts/reconcile_customers.py
       psql -d retail_intel -f sql/data_validation.sql

To reload, use `python scripts/load_postgres.py --replace`. It **drops the `raw` and `analytics` schemas** first.
The load runs as one transaction, so a failure leaves the database unchanged.
