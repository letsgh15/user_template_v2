# CLAUDE.md

Ten plik opisuje repozytorium dla Claude Code.

# Demo Terraform na Azure (szkolenie)

Pracujesz w ograniczonej demo. Masz uprawnienia Contributor **tylko** na jednej,
już istniejącej grupie zasobów. Poświadczenia i nazwa RG są w zmiennych środowiskowych
(`ARM_*`, `TF_VAR_resource_group_name`, `TF_VAR_location`), więc nigdy ich nie wypisuj i nie
zapisuj do plików.


## Zasady

- Grupa zasobów **już istnieje**. Używaj `data "azurerm_resource_group" "main"`, nigdy `resource`.
- Wszystkie zasoby tworzysz w tej RG i w regionie z `var.location`. Nie wpisuj regionu na sztywno.
- Tagi bierz z RG: `tags = data.azurerm_resource_group.main.tags`.
- Nie zmieniaj `resource_provider_registrations = "none"` w `providers.tf`. Providery są zarejestrowane
  przez prowadzącego, a Twoja tożsamość nie ma do tego uprawnień.
- Dozwolone rozmiary VM: tylko `Standard_B1s` (1 vCPU). Limit vCPU na region dla całej subskrypcji to 10,
  więc **maksymalnie 1 VM na kursanta jednocześnie** — usuń poprzednią VM (`terraform destroy`), zanim stawiasz kolejną.
- Zakazane (polityka Azure zablokuje): Azure Firewall, Bastion, VPN/ExpressRoute Gateway, Application Gateway,
  NAT Gateway, AKS, Databricks, Synapse, Cosmos DB, Cognitive Services, Front Door/CDN. Uwaga: `plan` dla nich
  przechodzi, a odrzuca je dopiero `apply`. Inne regiony niż `var.location` też blokuje polityka.
- Nazwy storage account, Key Vault itp. muszą być globalnie unikalne. Dodaj losowy sufiks (`random_string`).
- Nie próbuj obchodzić uprawnień ani polityk. Przy `AuthorizationFailed` albo `RequestDisallowedByPolicy`
  zaproponuj tańsze lub mniejsze rozwiązanie albo powiedz użytkownikowi, że to blokada demo.
  `QuotaExceeded` zwykle oznacza, że VM już stoi (najpierw `destroy`). `AADSTS7000215` to wygasły sekret
  (ważny 7 dni), a nowy plik `.env` wydaje prowadzący.

## Sposób pracy

1. Zmień kod (`main.tf`, `variables.tf`, `outputs.tf`). Po każdej edycji hook uruchamia `fmt` i `validate`.
2. `terraform plan` (albo `/plan-review`, żeby dostać recenzję planu).
3. Pokaż użytkownikowi krótkie podsumowanie planu i poproś o zgodę.
4. `terraform apply` **bez** `-auto-approve`. Użytkownik zatwierdza go sam.
5. Zweryfikuj wynik (`terraform output`, `az resource list -g $TF_VAR_resource_group_name -o table`).

Odpowiadaj po polsku, zwięźle.

## Plan commitów

Pracujemy według planu wielocommitowego. Najpierw przejrzyj repozytorium i zaproponuj kolejność commitów.
Każdy commit ma mieć jeden cel, dać się osobno zrecenzować i pozostawić projekt w działającym stanie.
Commituj małe zmiany.

## Komendy

```bash
source ~/.tf-training/studentNN.env   # w każdej nowej sesji terminala (nie czytaj tego pliku)
terraform init
terraform fmt -check -recursive -diff && terraform validate   # to samo robi CI (tam: init -backend=false)
terraform plan
./scripts/login.sh                    # opcjonalnie: az login jako service principal (do `az resource list`)
python3 scripts/check.py              # ruff + terraform fmt/validate (--fix naprawia formatowanie)
terraform plan -out=tfplan && terraform show -json tfplan | python3 scripts/plan_check.py -
                                      # sprawdza plan pod zasady demo (Azure Policy odrzuca część zasobów dopiero przy apply)
pytest                                # wszystkie testy
pytest --cov=scripts --cov-branch --cov-report=term-missing --cov-fail-under=80   # testy z progiem pokrycia, jak w CI
mutmut run && mutmut results          # testy mutacyjne scripts/ (~20 s), lista niewykrytych mutantów; `mutmut show <nazwa>` pokazuje diff
pytest test/test_plan_check.py::test_second_vm_is_rejected_even_if_first_already_exists   # jeden test
```

Testy Pythona (`pytest`, katalog `test/`) dotyczą tylko skryptów `scripts/check.py` i `scripts/plan_check.py`,
a CI uruchamia je w jobie `pytest` z pokryciem gałęzi
(minimum 80%, raport `coverage.xml` jako artefakt `coverage-report`). Po nim job `mutation` uruchamia `mutmut` i wymaga mutation score co najmniej 60%
(artefakt `mutation-report`). Testy muszą importować skrypty przez `from scripts import ...`, inaczej `mutmut` nie dopasuje mutantów. Kod Terraform weryfikują `fmt` + `validate` + `plan`.
`check.py` uruchamia ruff tylko na `scripts/`, a CI (job `ruff`) także na `test/`, więc przed PR-em
uruchom też `ruff check scripts test && ruff format --check scripts test`.
Wersje pytest, pytest-cov i mutmut są przypięte w `requirements-dev.txt`, a ruff nie jest przypięty. Devcontainer instaluje tylko ruff, więc resztę trzeba doinstalować (`pip install -r requirements-dev.txt`).

## Architektura

- Płaski root module, bez podmodułów i bez zdalnego backendu (stan lokalny). `terraform.tfstate` jest **śledzony w gicie**
  (job CD commituje go po `apply` z `[skip ci]`), więc lokalny `apply` zostawia zmodyfikowany plik w `git status`.
  Nie commituj go ręcznie razem ze zmianami kodu. `*.tfstate.backup` jest ignorowany. Zasoby są podzielone na pliki
  tematyczne: `network.tf`, `security.tf` (`random_string.suffix`), `monitoring.tf` (action group; alert
  na usunięcie RG to zadanie dla kursantów), `main.tf` (`data` RG + output). Zmienne są w `variables.tf`, a `alert_email` w `monitoring.tf`.
- Pliki `*.disabled` (`vm.tf.disabled`, `storage.tf.disabled`) to gotowe, wyłączone przykłady ćwiczeń
  (VM nginx `Standard_B1s`, storage account). Terraform je ignoruje. Włączasz je przez usunięcie
  rozszerzenia `.disabled`. Pamiętaj o limicie 1 VM. `vm.tf` czyta klucz `~/.ssh/id_ed25519.pub` (musi istnieć)
  i ma własny VNet/NSG (port 80 otwarty). `storage.tf` bierze sufiks z `md5` ID grupy zasobów, a nie z `random_string`.
- Alert activity log (zadanie kursantów) ma `location = "global"`, więc jest jedynym wyjątkiem od zasady `var.location`.

## Automatyzacja w `.claude/`

- `settings.json`: allowlista read-only komend `terraform`/`az`. `apply`/`destroy` wymagają zgody (`ask`).
  Zablokowane są `az login/role/policy/provider`, odczyt kluczy (`az ... keys list`, `az keyvault secret`), `printenv`/`env` i odczyt `~/.tf-training/`.
- Hooki: `guard-terraform.sh` (PreToolUse) blokuje `apply`/`destroy` z flagą auto-approve. Dopasowuje tekst
  całego polecenia, więc daje fałszywe alarmy, gdy takie słowa są w treści heredoca. `tf-check.sh` (PostToolUse)
  robi `fmt` + `validate` po edycji `.tf` (wymaga `jq` i wcześniejszego `terraform init`).
- `/plan-review` uruchamia `terraform plan` i przekazuje wynik subagentowi `tf-reviewer` (tylko odczyt).
- `scripts/plan_check.py` ma na sztywno listę zakazanych typów zasobów, dozwolone regiony (`westeurope`, `global`),
  rozmiar `Standard_B1s` i limit 1 VM. Przy zmianie zasad demo zaktualizuj też ten skrypt i jego testy.
- `.devcontainer/` (Codespaces): Terraform, `az`, Python 3.11 i Claude Code. Poświadczenia `ARM_*` i `TF_VAR_*` pochodzą
  z Codespaces secrets, a nie z pliku `.env`. `.github/rulesets/protect-main.json` wymaga PR i 1 aprobaty do `main`.
- CI: `.github/workflows/ci.yaml` (joby: `check` = fmt + validate, `ruff`, `pytest`, `mutation` oraz `trivy config` dla HIGH/CRITICAL,
  na razie tylko raportujący, na PR/push do `main`). `cd.yaml` uruchamiany ręcznie (plan, potem apply za zatwierdzeniem w środowisku `production`).
  `codex-review.yaml` robi code review PR-a: Codex układa checklistę (maks. 12 punktów tak/nie) z zasad w tym pliku
  i ocenia nią diff.
- `INSTRUKCJE.md` to instrukcja dla kursanta (setup, zasady, typowe błędy). Przy zmianie zasad demo aktualizuj
  ją razem z tym plikiem i z `.claude/agents/tf-reviewer.md` (ten dopuszcza więcej rozmiarów VM niż `Standard_B1s`
  i nie wymienia Front Door/CDN).
