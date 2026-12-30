# Checklista code review

Na każdy punkt odpowiedz „tak” albo „nie”. „Tak” oznacza zgodność, „nie” wymaga poprawki przed scaleniem.
Jeśli zmiana nie dotyczy punktu, wpisz „nie dotyczy” z krótkim uzasadnieniem.
Źródłem zasad jest `CLAUDE.md`, w nawiasie podana jest jego sekcja.

## Kod Terraform

- [ ] **1. Grupa zasobów:** czy RG jest tylko odczytywana przez `data "azurerm_resource_group" "main"`,
      bez żadnego `resource "azurerm_resource_group"`? *(Zasady)*
- [ ] **2. Miejsce:** czy każdy zasób, który ma `resource_group_name`, bierze go
      z `data.azurerm_resource_group.main.name`? *(Zasady)*
- [ ] **3. Region:** czy każde `location` w kodzie to `var.location`, z jedynym wyjątkiem `"global"`
      dla alertu activity log? *(Zasady; Architektura)*
- [ ] **4. Tagi:** czy każdy zasób obsługujący tagi ma `tags = data.azurerm_resource_group.main.tags`? *(Zasady)*
- [ ] **5. Provider:** czy w `providers.tf` nadal jest `resource_provider_registrations = "none"`? *(Zasady)*
- [ ] **6. VM:** czy po zmianie jest najwyżej 1 VM i ma rozmiar `Standard_B1s`,
      a poprzednia VM jest usuwana przed utworzeniem kolejnej? *(Zasady)*
- [ ] **7. Zakazane usługi:** czy `scripts/plan_check.py` kończy się kodem 0, a w planie nie ma usług
      z listy zakazanych? *(Zasady; Komendy)*
- [ ] **8. Unikalne nazwy:** czy nazwy globalne (storage account, Key Vault) mają sufiks
      z `random_string`? *(Zasady)*

## Bezpieczeństwo i proces

- [ ] **9. Sekrety:** czy diff nie zawiera wartości `ARM_*`, `TF_VAR_resource_group_name`
      i `TF_VAR_location` ani plików `.env`? *(wstęp)*
- [ ] **10. Stan:** czy `terraform.tfstate` jest poza commitami ze zmianami kodu? *(Architektura)*
- [ ] **11. Weryfikacja:** czy `terraform fmt -check -recursive`, `terraform validate` i `terraform plan`
      przechodzą bez błędów? *(Sposób pracy; Komendy)*
- [ ] **12. Commity i spójność:** czy każdy commit ma jeden cel, a zmiana zasad demo obejmuje też
      `INSTRUKCJE.md`, `.claude/agents/tf-reviewer.md` i `scripts/plan_check.py` z testami?
      *(Plan commitów; Automatyzacja w `.claude/`)*

## Znane niejasności

- **Punkt 3:** `azurerm_monitor_action_group` ma w planie `location = "global"`. To wartość domyślna providera,
  a nie wpis w kodzie, więc nie łamie zasady.
- **Punkt 8:** `storage.tf.disabled` używa sufiksu z `md5` ID grupy zasobów. `CLAUDE.md` to opisuje,
  ale nie nazywa wyjątkiem.
- **Punkt 9:** nazwa RG jest zapisana w śledzonym `terraform.tfstate`, co kłóci się z zasadą
  „nie zapisuj do plików”.
