from jobdraft import fingerprint


def test_same_job_written_differently_is_one_job():
    a = fingerprint.compute("Northwind Technologies Pvt. Ltd.", "Data Engineer", "Bengaluru")
    b = fingerprint.compute("Northwind", "data  engineer", "Bangalore")
    assert a == b


def test_unnamed_postings_are_told_apart_by_their_words():
    a = fingerprint.compute(None, "Lead", "Berlin", text="Run the payments team.")
    b = fingerprint.compute(None, "Lead", "Berlin", text="Run the search team.")
    again = fingerprint.compute(None, "Lead", "Berlin", text="run the  payments team")
    assert a != b and a == again


def test_company_domain_wins_over_the_models_wording():
    a = fingerprint.compute("North Wind", "Lead", "Berlin", contact_email="jobs@northwind.example")
    b = fingerprint.compute("Northwind GmbH Group", "Lead", "Berlin", contact_email="hr@northwind.example")
    assert a == b


def test_one_recruiters_two_clients_stay_apart():
    a = fingerprint.compute("Fabrikam", "Lead", "Berlin", contact_email="r.lee@gmail.com")
    b = fingerprint.compute("Contoso", "Lead", "Berlin", contact_email="r.lee@gmail.com")
    assert a != b


def test_a_link_to_a_home_page_does_not_identify_a_job():
    a = fingerprint.compute("Fabrikam", "Lead", "Berlin", apply_url="https://jobs.example/")
    b = fingerprint.compute("Contoso", "Lead", "Berlin", apply_url="https://jobs.example/")
    assert a != b
