# ARPAT Toscana per Home Assistant

[![GitHub release](https://img.shields.io/github/v/release/m0m4x/ha-arpat-toscana?display_name=tag)](https://github.com/m0m4x/ha-arpat-toscana/releases)
[![HACS validation](https://github.com/m0m4x/ha-arpat-toscana/actions/workflows/validate.yml/badge.svg)](https://github.com/m0m4x/ha-arpat-toscana/actions/workflows/validate.yml)
[![hassfest](https://github.com/m0m4x/ha-arpat-toscana/actions/workflows/hassfest.yml/badge.svg)](https://github.com/m0m4x/ha-arpat-toscana/actions/workflows/hassfest.yml)

**ARPAT Toscana** porta in Home Assistant le misure della qualità dell’aria delle stazioni della rete regionale toscana. Per ogni stazione puoi scegliere quali dati acquisire, senza chiavi API né configurazione YAML.

| Tipologia | Cosa mostra | Controllo aggiornamenti |
| --- | --- | --- |
| Dati orari Near Real Time (NRT) | Ultima misura oraria per inquinante | Ogni 30 minuti |
| Indicatori giornalieri | Medie e massimi dell’ultimo bollettino | Ogni 2 ore |
| Superamenti limiti giornalieri | Numero di inquinanti oltre soglia, calcolato localmente | Ogni 2 ore |

Gli intervalli indicano quando Home Assistant interroga ARPAT. La frequenza di pubblicazione dipende dalla stazione e dal tipo di dato.

## Aggiornamento alla 0.3.0

L’integrazione passa dai precedenti endpoint di `opendata.arpat.toscana.it` alle [API REST ufficiali di ARPAT (Swagger)](https://api.arpat.toscana.it/swagger/aria/). Se provieni dalla **0.2.0**, aggiorna e riavvia Home Assistant. Le stazioni, le opzioni e gli identificativi univoci delle entità restano invariati.

> **Verifica le automazioni che usano i superamenti.** Il sensore conserva lo stesso identificativo, ma ora l’integrazione calcola il valore dal bollettino completo. Il risultato può differire da quello del precedente servizio `superamenti_json`.

**Dalla 0.1.x** la migrazione mantiene attivi i dati orari e i superamenti. Le vecchie entità orarie vengono rimosse e ricreate per i parametri rilevati. Puoi attivare gli indicatori giornalieri da **Configura**.

## Installazione

### HACS

[![Apri ARPAT Toscana in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=m0m4x&repository=ha-arpat-toscana&category=integration)

1. Apri il repository con il pulsante. Se preferisci aggiungerlo a mano, in **HACS → ⋮ → Repository personalizzati** inserisci `https://github.com/m0m4x/ha-arpat-toscana` e scegli **Integrazione**.
2. Scarica **ARPAT Toscana** da HACS e riavvia Home Assistant.

### Manuale

Scarica lo ZIP dei sorgenti dall’[ultima release](https://github.com/m0m4x/ha-arpat-toscana/releases/latest). Estrai la cartella `custom_components/arpat_toscana` e copiala in modo che il file `manifest.json` si trovi in `/config/custom_components/arpat_toscana/`. Riavvia Home Assistant.

## Configurazione

[![Aggiungi ARPAT Toscana a Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=arpat_toscana)

1. Apri **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e cerca **ARPAT Toscana**.
2. Seleziona la stazione e almeno una tipologia di dati, quindi premi **Invia**.
3. Ripeti la procedura per ogni altra stazione da monitorare.

![Scelta della stazione e delle tre tipologie di dati](https://raw.githubusercontent.com/m0m4x/ha-arpat-toscana/main/docs/images/config-flow.png)

Ogni stazione corrisponde a un dispositivo. Per cambiare la selezione, apri **ARPAT Toscana → Configura**. Se deselezioni una tipologia, l’integrazione rimuove le relative entità dal registro.

## Come leggere i sensori

Una stazione può pubblicare **NO₂ e O₃** tra i [dati orari](https://www.arpat.toscana.it/dati-in-tempo-reale/) e **PM10 e PM2.5** solo nel [bollettino giornaliero](https://www.arpat.toscana.it/bollettino/bollettino-giornaliero-qualita-dellaria/). Per il particolato, abilita anche **Indicatori giornalieri**.

- **Dati orari.** Il sensore compare dopo il primo valore numerico rilevato nello storico o nei successivi aggiornamenti. Se manca la misura nell’ultima ora pubblicata per la stazione, lo stato diventa **Sconosciuto**. L’integrazione non riutilizza la misura precedente.
- **Indicatori giornalieri.** Con `n.d.` il sensore è **Sconosciuto**. Un trattino (`-`) indica un parametro non applicabile e non genera un nuovo sensore.
- **Data e ora.** Controlla gli attributi `data_osservazione` e, per i dati orari, `ora` (ora solare). Per i superamenti usa `data_bollettino`.

### Superamenti limiti giornalieri

L’integrazione conta una sola volta ciascun inquinante oltre soglia. Se il PM10 supera la soglia giornaliera e il NO₂ supera quella oraria per tre ore, il sensore vale **2**.

| Inquinante | Indicatore del bollettino | Condizione |
| --- | --- | ---: |
| PM10 | Media giornaliera | > 50 µg/m³ |
| NO₂ | Massimo orario | > 200 µg/m³ |
| SO₂ | Massimo orario | > 350 µg/m³ |
| CO | Massimo delle medie mobili su 8 ore | > 10 mg/m³ |
| O₃ | Massimo orario, soglia di informazione | > 180 µg/m³ |

Il conteggio è indicativo e considera solo le [soglie ARPAT](https://www.arpat.toscana.it/limiti-di-riferimento-d-lgs-155-2010/) riportate in tabella. **Zero** indica che nessun parametro verificato supera la soglia. Se manca un dato necessario o nessun parametro è verificabile, lo stato è **Sconosciuto**.

Gli attributi `parametri_verificati`, `parametri_mancanti` e `dettaglio_superamenti` spiegano il risultato. L’attributo `contatore_superamenti` degli indicatori giornalieri riporta invece il progressivo annuo del PM10, quando disponibile.

## Risoluzione dei problemi

Se un sensore risulta **Non disponibile**, controlla la connessione a `api.arpat.toscana.it` e cerca `custom_components.arpat_toscana` in **Impostazioni → Sistema → Registri**. Se l’unità di misura ricevuta per un dato orario è incompatibile, l’integrazione scarta il valore e registra un avviso.

Per [segnalare un problema](https://github.com/m0m4x/ha-arpat-toscana/issues), indica le versioni di Home Assistant e dell’integrazione, la stazione, la tipologia di dati e l’ora dell’osservazione.

## Fonti e licenza

Progetto indipendente, senza affiliazione con ARPAT. Codice distribuito con [licenza MIT](https://github.com/m0m4x/ha-arpat-toscana/blob/main/LICENSE).

[ARPAT, Agenzia regionale per la protezione ambientale della Toscana](https://www.arpat.toscana.it/open-data/), pubblica i dati con licenza **Italian Open Data License 2.0**.

La [specifica OpenAPI](https://api.arpat.toscana.it/app/air/pub/swagger/aria.json) descrive i quattro endpoint utilizzati per le stazioni (`rete/stazioni`), le misure orarie (`nrt/banca_dati` e `nrt/ultimi_valori`) e il bollettino (`bollettino/completo`).
