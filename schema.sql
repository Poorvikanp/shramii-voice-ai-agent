DROP TABLE IF EXISTS schedule, call_responses, waiting_list, visits, technicians, customers;
CREATE TABLE customers (id INT PRIMARY KEY, name TEXT, phone TEXT, do_not_call BOOLEAN DEFAULT FALSE);
CREATE TABLE technicians (id INT PRIMARY KEY, name TEXT);


CREATE TABLE visits (
    id SERIAL PRIMARY KEY,
    customer_id INT REFERENCES customers,
    appliance TEXT,
    visit_date DATE,
    slot TEXT,
    status TEXT DEFAULT 'booked'
);
CREATE TABLE waiting_list (position INT PRIMARY KEY, customer_id INT REFERENCES customers, appliance TEXT);
CREATE TABLE call_responses (id SERIAL PRIMARY KEY, customer_id INT REFERENCES customers,
  key_pressed TEXT, outcome TEXT, created_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE schedule (technician_id INT REFERENCES technicians, visit_date DATE, slot TEXT,
  customer_id INT REFERENCES customers, status TEXT, reason TEXT,
  UNIQUE (technician_id, visit_date, slot),   -- no double booking
  UNIQUE (customer_id, visit_date));
