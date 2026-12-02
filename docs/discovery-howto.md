# Dropbox map: how to run it (one page)

A list of names, folders, sizes and dates from the firm's Dropbox. It never opens or downloads a file. The list stays
on this laptop. Needs python3 3.9 or newer (the Mac's own is fine); check with `python3 --version`.
Nothing to install.

## 1. The firm's admin makes a read-only key (5 minutes)

1. Go to dropbox.com/developers/apps and choose **Create app**.
2. Choose **Scoped access**, then **Full Dropbox**. Name it, for example `discovery-map-<firm>`.
3. Open the **Permissions** tab. Tick **files.metadata.read** only. Untick everything else. Click **Submit**.
4. Open the **Settings** tab. Under **Generated access token**, click **Generate**. This is the key.
5. Do not email or save the key. Paste it straight into the prompt in step 2. It lasts about 4 hours.

## 2. Trial on one folder first

```
python3 tools/dropbox_map.py scan --path "/Jobs/2021" --out trial.sqlite
python3 tools/dropbox_map.py ask jobs --db trial.sqlite
```

It asks for the key (typing is hidden), prints progress, and ends with a check: files, folders, GB, counts by type,
and the share it could not classify.

## 3. The whole Dropbox

```
python3 tools/dropbox_map.py scan --out registry.sqlite
```

Keep `registry.sqlite` on this laptop or in the firm's own Dropbox. Never in our repo or our storage.

## 4. Look at it

```
python3 tools/dropbox_map.py ask jobs                      # jobs with drawings and a take-off
python3 tools/dropbox_map.py ask types                     # counts by type and year
python3 tools/dropbox_map.py ask largest --depth 2         # biggest folders
python3 tools/dropbox_map.py ask files --type drawing --job J-101
python3 tools/dropbox_map.py mark "/Jobs/J-101/Take-off.xlsx" --golden    # a golden-set candidate
python3 tools/dropbox_map.py mark --job "J-101 Example" --golden            # all its drawings and take-offs
python3 tools/dropbox_map.py ask golden
```

## 5. Fit the rules to the firm's naming

```
python3 tools/dropbox_map.py rules rules.json      # writes the defaults
# edit rules.json: add a document type rule or a job pattern, or set job_depth (counted from where the scan started):
#   whole-Dropbox scan of /Jobs/<year>/<job>/   ->  "job_depth": 3
#   scan started with --path /Jobs/<year>       ->  "job_depth": 1
python3 tools/dropbox_map.py classify --rules rules.json
```

## If it stops

- **Stopped, or the laptop slept, or you pressed Ctrl+C:** run the same command again. It carries on from where it
  stopped.
- **"The key was refused or has expired":** make a new key (step 1.4) and run the same command again.
- **"Dropbox says slow down":** nothing to do. It waits and carries on.
- **"Dropbox reset the listing":** run again with `--fresh`.
- **"That folder was not found":** check `--path`. It starts with `/` and matches the Dropbox folder name.
- **Team folders missing:** the firm uses a team space. Ask the admin for the team's root namespace id and add
  `--namespace <id>`.
- **"cannot check Dropbox's certificate"** (CERTIFICATE_VERIFY_FAILED): it stops at once. Fix, then run the same
  command again:
  - Python from python.org: run `Install Certificates.command` in the Python folder in Applications. Only that
    installer has it.
  - Apple's python3, or any other: add `--ca-file /etc/ssl/cert.pem` (the Mac's own certificate list).
  - Still failing: `pip3 install --user certifi`, then add `--ca-file "$(python3 -m certifi)"`.
    (`export SSL_CERT_FILE=...` with the same path also works for most Pythons; `--ca-file` always does.)
