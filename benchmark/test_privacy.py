"""Generic repository hygiene & zero-PII/secret/local-path audit tests."""

from __future__ import annotations

import hashlib
from pathlib import Path
import re
import subprocess
import unittest
import zipfile

ROOT_DIR = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".tmp", "__pycache__", "node_modules", ".private", ".research"}
SELF_PATH = Path(__file__).resolve()

PATTERNS = {
    "user_home_path": re.compile(r"[A-Za-z]:\\Use" + r"rs\\|/Use" + r"rs/|/ho" + r"me/", re.I),
    "runtime_cache_path": re.compile(r"codex" + r"-runtimes", re.I),
    "internal_host_email": re.compile(r"[A-Za-z0-9._%+-]+@(?:local" + r"host|[A-Za-z0-9.-]+\.inva" + r"lid)\b", re.I),
    "private_or_overlay_ip": re.compile(
        r"\b(?:100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])|192\.168|10\.(?:25[0-5]|2[0-4]\d|[1-9]?\d))\."
        r"(?:25[0-5]|2[0-4]\d|[1-9]?\d)\.(?:25[0-5]|2[0-4]\d|[1-9]?\d)\b"
    ),
    "kr_phone": re.compile(r"\b01[016789][-\s]\d{3,4}[-\s]\d{4}\b"),
    "api_token": re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9-]{15,})\b"),
    "gas_webapp_exec_url": re.compile(r"script\.google\.com/macros/s/[A-Za-z0-9_-]{10,}"),
    "legacy_cohort_token": re.compile(r"sg-cohort-" + r"2026"),
}

ALLOWED_EMAIL_SUFFIXES = ("@users.noreply.github.com",)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
ORG_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z]{2,}|[\w가-힣]+")

# SHA-256 digests (lowercased UTF-8) of de-identified institution/municipality/dataset/domain strings
BLOCKED_DEIDENTIFIED_SHA256 = {
    "0086c9cf971f1b13cbdee30e66beefadda2aed011bfb1a7b2925104d614084d6",
    "047b67521f2e4e5137063cb911551fa2e2b238fa4ed164dc946dfff452c81019",
    "048ef57eff7b7735b5175be1881db41e331219b24085571065e181ed428ba6e4",
    "05b0aae20232d424b73adf361d66825e7ff5dfded52b9b9650f9622ab23cdecb",
    "06923e296835e7cc15235362983c05fe73e29c2491b040bc12fedba6865d3ca5",
    "0745c3fc505642cd0a11c7509cfbf6ab7c0f728e597ea1fe9782ca061dd61369",
    "0ab26106a88fe29f50a26e91d5f1ed67fbe6e96ae81dedfe9c9d1c51f8fcc5ec",
    "0c543532cc74ec4d86c06b1fe85edd33a4381e6ab05d44f08469d1eff98fc3fa",
    "0d0521832bfdda01fc20816dcf8c9d1b3b49f276ec06bb426e379215e1d5db07",
    "0e1499f680e4d77e8c572af10293f03754a3520daf48178c9d0f6770df55df04",
    "0e2ccb4d8d4f7f36ba224daebaba62a28d9c2fedf02e1263d0a81062b158a29d",
    "0ec5955856c0a15abc7d71b7c0601285a8595f08b20fc272032868a6d95e5142",
    "10361296aab70856aa04908d77abc6e458afbb67687ee2a3b956a7fbabcccd2b",
    "11a11d32c04c13a8b1770a948cc6f711599c9db7bdbf4cbcbd4c613adfcda1dd",
    "11b68de9eaea6de882532d042f7c367bffc2f0ff9cb0cad447257d08ff59afa9",
    "12ca9591fc3ea9321cabed90bbd6cffa80dd2f9580c9e304304a1bb3d7e46beb",
    "14c5c05a6dc37cf34c767aaf95a6593f05bd3579a5742d3d6a4994ba02ba4894",
    "152dfe5f1f8d1a56d7b5e1400d2fde36996e1fee2f6d5da950474c865a30c243",
    "170f6030fc2e36cfa8f4a8507c9463323e2f4667c300abfe2ff8b34633cf22b6",
    "18c67a73511452492872a3406e38560082d3ccdfa6900530d48a4036a35751e6",
    "1ebf8e02a98092e84435a7c8839bc8c036102bd1963e8070d5c2311c5f96cc69",
    "1eed36a7baf1bb110ef8ba48e903374b15cf993a1e7cadd47d4902a1e564b9ab",
    "216daee81557bec05d46c7054a9358ed84e9e87022e74cb763ddd0e29737c877",
    "21ce946a0df2870209066b656168b51a0a68f233466fa72a7bacf4f007a9aa8f",
    "221ad9cc47d9a06c8d1fc458247c307f57f7bb146a521b4539aeeaf301a95ff3",
    "2931e635f0a484aa54b6b3bfdf957aa9783c293bb27ecf2fb248f2191dba9952",
    "2bb40c4e018834945558b39245a1a1866417290df586c9499cb6b39331a5199b",
    "2e7eb1132cb09773dd8b23c67861012cda3c19bff9fa8098d338447eb8bf9f40",
    "2ea9c35ca5a31f611ea9b959e5974abcfa2392ed1afda1d3ae3e3640bc8ac7fb",
    "31f983fee5612db6e62ab607bb86f1ff70f8a730b53d85cfbdffdf79199012b6",
    "3cfbdbc424ff44251ea398b9572555b8c309ed500bc7976fa3712c54b6608dfe",
    "3d31b5e4e6f44622e848041ac93c3d4af660a62ab7b71ad940cbe30d232e713b",
    "3d5e4c26e3c56b92159bd831fb3e23858c7322d5f6c6c35aec092258035ce85b",
    "3f07b52b68cec9a19c4893f762d1ff90dbb03d0cac559310f264511b6720c33c",
    "428de1dca8ec667f0e5cf3e6382974ebf7295fc606137a05c8cd4a3a9980ef1a",
    "43289e259c90c69c2f0bc9aa0257054f6f080a68888a4af5a60eaafbd53ed841",
    "4369d46abeb5f3054681db917409f707fcf235bbbd1a32fa3de0ac7e1d45ad6a",
    "48846a1858bba955a296fa95fd9bbbf5e18a3d12362099292e62f03780cf361c",
    "4b56fb65404f839130e5c1dc3f6737828ff86dba4cc7eb00c6eea265ec54f9d5",
    "4dec92b9a318a6095fdd91057175a4a2397626b1fb798f6881a7993f8a52ff72",
    "4e6f7fa14b79789297146ddb4db26bb01d44e5afc48f21f1b3a66a3f14abcd75",
    "501820e7ca41e8839556a8234643076c153ea7c2a1deaf746d9e1838b5cc86ae",
    "510eeae1848589ea5f9e4cc74933a5955cc89e5b719799d57999d5a9c65879cf",
    "51500f28b6c3bae1c179e57e961f5a41295d7b476d8187314558c511fc7678de",
    "51dabbb5cb1c1e7488638a00af8cb5b282fdaa220fea390ee86888631490a584",
    "52b0bcf294a891368ba9c20fe43d38247186dce6807cf90896f4454e1951b663",
    "54b87c1a70194c337e21086d1c857d4686c6720cab0d04598a2292e0b3d9fe68",
    "5602b111c34a5c39c182aa6611ffd845c52a1813dea3a9b91c1c2a949aea9ca4",
    "594185a6c1e36efe06180413f731f4493893260e677009b6764c0d83ebe21fb7",
    "5bf695da8a4ca89f2916d3580884a37935666ab4742cfd1d19bdaf65f844335e",
    "5e46a5122545d8cb688389faf39131ab445d8e24def96b10915eb91b6e6da58a",
    "5f264129fe9f7b06eb30127bf61b8f07c8b0de659018abd0a690e380ca9b6283",
    "6083752126c0326ce3da98c044166f4e10201be8285ea652b5788f2af7c887b2",
    "610f53aaa6e017aa176a5b0aa84f5756941864fb3a789f254b84647a5a091338",
    "624f5a730b925c81c69a82b104845d9628f790adfaab7643c8614e623e87f850",
    "628fecb264d2e97260acac7da9be7651fe85f64c85334e8026a30eeed7ee460d",
    "66957d5a52ae0530edbe0ebe8287205bf92da373e4eb8b8277a1ad5c2288b439",
    "68ea635fd75f802d4be0ab4a99404ec457dc6c878df051e8fe26466036b98dfd",
    "690e1039720cc57e19317a63a0b1cf2ba052bc74022126b64fc8bcebb753901f",
    "6acd123ec8eaf2ae577d17d649b9ca81d9e2046dc2311e3fb18d2f9858e865d6",
    "6bef4dee8a960004494e21d2957962aae9ad82263a980f49c218c2f166f81c92",
    "6bf7f183181f6f04dfe5aed0003016f7678a8cabc0b6f93c2de3a8073d9468b2",
    "787a80b8da625d6cd5f6536bb0e766128c0e154274770fede5ed13f538a9405e",
    "788c685fae75cb9322cf6e0f30d3cd60ee9f15fe306041ac8d5c92b0be96a88a",
    "79f8f2d18a350612b27acb4e88e5a1b8bd0b6de67270f28eaa4d9b345f1c6957",
    "7a3c4ec15d57b48b4b1fef4ec107d84a993e5b40254cd01918e69251c51ee2cc",
    "7aa7e3b24beb0bbdd682061410b37d9523e5dcc98adc56ce8487104dce5a83df",
    "7ab68cbe39e768bd689814358a367ba3baecdee515548cd2edb7469faea02f3f",
    "7c620a4613262d9a944fdca8d241c939096c15cb28c42f260775ca8c95194d06",
    "7c864d0091c071c1776d4f53ebbc8aeb097983bf08df8e60f5381d7b6d7474c9",
    "7c903bb77a9f01db536a08d0eb5ecbd67caa4fcfcc33c468aff701cebea0f997",
    "81945956280908f3355b0ec0f597e183b48ef28d87f9de95b376adf776e7969e",
    "81d661606b0e8f32a56aeb58701c9b516efed7d26e24fd131137a68005b2ccd6",
    "84106201bae6f90a3aa19b7ee5f34368fe0c3018021e316296a65fe110f5f6d8",
    "841ae5e4be25907393206667bbccff9eec1adb2d900c6dcebd444480953abb42",
    "86f4eb183259f23b0ce3b074134e356ac7bb00676a4e80100d9e2712e5571d97",
    "86fbef41919ab8b8a76222f67a00c6e47d354beb44a6838f96debf931681e95e",
    "8b671263fbcf9db05e2cbc1216fce6c7995ea97c935929887355ddb808c49553",
    "8f57d8ff32225c4c151d6afa782d2f285a41ec3fe0a4cdaad7c87653f7be4c56",
    "90e992a2e39025f7447b565a919d16c187bb94453e947b6e3e07a1afbb9ebcc4",
    "920ade0bb2ca138fffea9da47a6626d9b63512d791c0c3d2c4617c6385d38fbd",
    "925dae4ac100f6ff302e8e7d7451258c06ac3efb9977b662f06c93cfe52d52cf",
    "949ec9767bf03657b0d4354ce18934525d7dce37054d6bb64d6924d10f38ca1a",
    "95add1f3536b46da3cfbf6da03b5dc86af42457d64a69679f7b56459d785a2d3",
    "99516dd638a5bd80a81cec1b843cf328a47147a4016baf7ae3caf86eb6535d92",
    "9ce1654226ba7780e6e9b3d8647e69a38fec558e2b1069e47c0766bf5dafbec1",
    "9d8f089782645cf0cb8fc29e357ba505f10e2c077a282e7584df9837dc6c8204",
    "9edc10454bfd942a36ebbd5c4df0c36b602fc5ba0b3388409bf0f684a3bb3243",
    "a1fd2570ceddc23b5fe6c7ccb76425705de197118d636310774f9adb54ad2c4e",
    "a2e6b3afa40f2b5b09966349f49aabc75fa86366bdffec6837320655640ead8e",
    "a3483f9a267174c11a206a7410c772c79a13fd939729d6880b84f522b8d27344",
    "a415ae4170f1d675581bb122781b3594708b4fc372a735c22acd6ce23b6cf036",
    "a4aae561b8a16aa10e0513f28259a1ff284629168dbda4113499b26d525de7aa",
    "a5c94556f81f1d221b25a37c9180d4f930f6e3e429ae77e70f1348e4c777e522",
    "a692aca9fbdf5f780f3a9458dc2ae6ad4dd54305cb5567b3ebdd6dd519c7ec58",
    "a8f0afdfb8c299b0e9f5995d1b0444e9c0d1257448ab191f576184e88c9d8002",
    "a908605a8fd16307b0c65f1ebed988e4100f5f815bd9378144b379702ddb750e",
    "aa4f08458d43e31f4354ef19c5bf758dda1c4580fa7bf77918aaa8cb71d8231f",
    "aa65bcf4e7db83aa89d246a3cad7405ecc4810473f53c4c5295e73e0e8fd3723",
    "af6564d37582771a899bc70ed99727c1859dd48fe04897f36b3d072654b213a9",
    "afe260ad29a33d565e7ad4220ef3017a2c97acb0d0a14ab498b7d348e7fa1efa",
    "b3487cc45418fb6bec63e40db5f88bc429a61e8f8a137b0d91c09b533db04758",
    "b47da0199da70bc8e95f27acbf8695198372624fd69503b67943d3253dbcc60e",
    "b4fa383070e750054dff37e3a772e1524e50505b938c3b273ca955db3a4ccf9f",
    "b7253e7c7ddcbdf9ff194833b26be5d761d79245d50eb478c568947370ec103d",
    "b9f2b7a1eb7bfcd6d82aa3a941373c5213c030105a226f43cbfb14ab5a0b0033",
    "bb25bbca17ed7be44454cb66cbb1e48255e2112ef0a23cde6270c9def5af7215",
    "bd2b8d32c4081e1907e159ea3ef01a5c7d8698450eee9aba83d29bb37d93142c",
    "bd726efcb2b465825aa4c8a42fa2f95403ef0dee3c604cf2d5d125a674fec4de",
    "bdf14c18ec7723f3950f9f830d4ee7b12648e7804b4e8f91c9e47cb6c974def7",
    "c0bf17aa63283252505edc189da426b8f06ea5a67ae05d91989cbae7647a88e2",
    "c28ee58f38d8aa019bdf4e22e8d51899f2d3e8d48d85ced1ecf98b7daa1c7d0a",
    "c40c3dd19b0d663426b5d9f56ac9bd5cdaec9f8fee1c75dfe3c1b7e858db38f5",
    "c4a967d39504342694cdfb8e9882a6b6fa12f2889d6316da5c79f2ceb535f3fa",
    "c695c66582860974c124787dea82ac32f7c9437c4503c22656be25be10d68ed7",
    "c766956134a867bc4ce8ade01d20c50729ab2678ea9ac538b6cd620bb0620b3c",
    "c7a074c9e4b3bcfadf359d50e9df9b07f4ba8bc3f7b8b2e23644d0b3b1bb9455",
    "c7c9f7875eac5d4334e73a35fff625cb332bc8ae84293999f8e062b3bc1eb19f",
    "cac7f121ea4cd3ef41e254c3169ab2d6c85a8b1db5c419c6c977ea2ccfe4815b",
    "cf751bae3adc0e825737af84e3d0e28962c928e2c0a00d383ec82a22e5937f84",
    "d0a0e456a9ab5c3ff703b05647f9876bb304f5683953c9ffd7c8dc997888317b",
    "d104dee51881c38450247f6be1dbb5b3a112cb808632b4da4e03831b44a19ba1",
    "d454ac0874a441eabc5374dac52de889a6e3706391f23b849a3b65f0fe286162",
    "d76ab98e7221bc1c52abeb0e917a7740212baf6c37d1b9a9774342abc8738b85",
    "d84754d72fde1ad358c141873adb5610bae14dcadc96e373e41b23c266f71805",
    "d874f18ab63cabde2bfcdad33acf65a8f79b89c46c98eb1cfd6a2fdce9fdab1f",
    "d87b7ab894c3a3e2bb359c72116918267b73a263c8bcc8bfa4d0e16c1bf871b5",
    "dc4e41a4abb9c4bd61b962e32a755a81c2eedf25ba5ad9b89a7b210556b8a61c",
    "dff85a8036fb179f392cc662c2815a933321aa807063db07eec743e78fb17ddc",
    "e06672ac0a0094f8509fa1cce088943f34093d7aaa00edba58aed68a6b2e745a",
    "e06855a7e3bbf67931ad647091ce36d144f194bc03a4d50581f02ee9a5aea857",
    "e20f48135b125c90673a7c301b69418aa26d890c7eef981b8e853ae058503532",
    "e33e4d5912ddd5081de4215b45e363f9c2bfc4a23c73ea000aecbba0bb6a1f5b",
    "e4427975f8b5527e121b1e65721bf7b501e3492de5aff3f5dc07cbc9da0f459f",
    "e58717efcadee719c842741a6925bd892d1d6d796704d1d4ef2e950425a325df",
    "e8d20ed6b20cc76a212f16b6816211f47373e6462458a0876afba3d6e79ab245",
    "e955483d12775be521bf3eb3bff60234cf64d067d235dafad55551565e6ba812",
    "e9e10b7d3bdf0aac6df0bb56e67f732179f7b173c817db7f77563abce239eac2",
    "ec552e382441d1881ffb10928bb38b96f59a9699e97540bcdd3b9b680d6a8d02",
    "ee661825cc73bebc3c49a6162bb73c134b2b49ed2e3b4787ec11088251ae0c7a",
    "eea3ffbdbf229bbc6ccf86929e6735592966d3a0d495d76194242d194d64488a",
    "f01acb34ba72833b18437c2da5009782a4c9e98cb11e3c160b34b9fa9c4c074f",
    "f079dd18e5ed514fcba557c98ae24ff1409fcde6a7b76066165f11745c09c1e0",
    "f272bdee6c8f5c55d817682c7ed499f9a1628a8ccb1a74f81fc0191f0be16a7f",
    "f5a56bce52338445669bb34e0b454b1d5a7916067384878032fc52e17b962d50",
    "f93bd60f79e1562dcebd7a31d5de701aebabc5e0bc4cf63ec0108a79302d70bc",
    "f99b2dcf91b79181b2012d6704d5a4b36026eab5e27ea42ddcf48268d979e134",
    "fa33652062d27584dd724b50b60eeced99ed5c37e0d2629c7fa64f396f919727",
    "fdf0a64ab85ab686b9a097d8721554716fcb2b17e1217a08c1a79690b2870e07"
}

DISALLOWED_TRACKED_RE = re.compile(
    r"^(?:"
    r"\.private/|"
    r"\.research/|"
    r"AGENTS\.md$|"
    r"docs/(?:manuscript-draft-ko\.md|irb-protocol-ko\.md|SurveyGuard-KR-report\.(?:pdf|html)|build_report_pdf\.py|render_pdf\.cjs)$|"
    r"mock-survey/(?:.*_raw\.json|driver_(?:r|tb).*\.cjs)$"
    r")"
)


def _iter_tracked_like_files() -> list[Path]:
    files: list[Path] = []
    for p in ROOT_DIR.rglob("*"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.name == "AGENTS.md":
            continue
        if p.is_file():
            files.append(p)
    return sorted(files)


class PrivacyAuditTests(unittest.TestCase):
    def test_no_paths_ips_tokens_or_personal_emails_in_text_files(self) -> None:
        violations: list[str] = []
        for p in _iter_tracked_like_files():
            if p.resolve() == SELF_PATH or p.suffix.lower() in (".png", ".pdf", ".xlsx", ".zip", ".gguf"):
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            cleaned = re.sub(r"data:image/png;base64,[A-Za-z0-9+/=]+", "BASE64_IMG", txt)
            cleaned = re.sub(r"\bSG[12]\.[0-9A-Za-z.]+\b", "SG_TOK", cleaned)
            rel = p.relative_to(ROOT_DIR).as_posix()
            for name, rx in PATTERNS.items():
                m = rx.search(cleaned)
                if m:
                    violations.append(f"{rel} [{name}]: {m.group(0)!r}")
            for em in EMAIL_RE.findall(cleaned):
                if not em.lower().endswith(ALLOWED_EMAIL_SUFFIXES):
                    violations.append(f"{rel} [email]: {em!r}")
        self.assertEqual(violations, [], f"Privacy/path violations found: {violations}")

    def test_no_deidentified_institution_names_or_identifying_domains(self) -> None:
        violations: list[str] = []
        check_dirs = ("field-study", "auditor", "docs", "guides")
        targets = [ROOT_DIR / "README.md"]
        for d in check_dirs:
            dp = ROOT_DIR / d
            if dp.is_dir():
                targets.extend(sorted(dp.glob("*")))
        for p in targets:
            if not p.is_file() or p.suffix.lower() not in (".csv", ".py", ".md"):
                continue
            txt = p.read_text(encoding="utf-8-sig", errors="replace")
            rel = p.relative_to(ROOT_DIR).as_posix()
            for tok in ORG_TOKEN_RE.findall(txt):
                digest = hashlib.sha256(tok.lower().encode("utf-8")).hexdigest()
                if digest in BLOCKED_DEIDENTIFIED_SHA256:
                    violations.append(f"{rel}: {tok!r}")
        self.assertEqual(violations, [], f"De-identified entity leak found: {violations}")

    def test_git_tracked_files_exclude_private_and_sensitive_assets(self) -> None:
        if not (ROOT_DIR / ".git").exists():
            return
        out = subprocess.check_output(
            ["git", "-C", str(ROOT_DIR), "ls-files"],
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        leaked = [line.strip() for line in out.splitlines() if DISALLOWED_TRACKED_RE.search(line.strip())]
        self.assertEqual(leaked, [], f"Sensitive/internal files remain tracked in git: {leaked}")

    def test_xlsx_docprops_have_empty_creator(self) -> None:
        for p in _iter_tracked_like_files():
            if p.suffix.lower() != ".xlsx":
                continue
            with zipfile.ZipFile(p) as z:
                if "docProps/core.xml" in z.namelist():
                    core = z.read("docProps/core.xml").decode("utf-8", errors="replace")
                    self.assertNotRegex(core, r"<dc:creator>[^<]+</dc:creator>", f"Non-empty dc:creator in {p}")
                    self.assertNotRegex(core, r"<cp:lastModifiedBy>[^<]+</cp:lastModifiedBy>", f"Non-empty lastModifiedBy in {p}")

    def test_license_terms_and_no_mit_leak(self) -> None:
        license_text = (ROOT_DIR / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("No Commercial", license_text)
        self.assertIn("Public-Sector Direct Official Use", license_text)
        self.assertIn("대한민국 공공기관 직접 공무 이용 특례", license_text)
        self.assertIn("CC BY-NC-ND 4.0", license_text)
        self.assertNotIn("MIT" + " License", license_text)
        forbidden = (
            re.compile(r"\bMIT" + r"\s+License\b", re.I),
            re.compile(r"MIT" + r"\s*라이선스"),
            re.compile(r"\bCC\s+BY\s+4\.0\b"),
        )
        violations: list[str] = []
        for p in _iter_tracked_like_files():
            if p.resolve() == SELF_PATH or p.suffix.lower() in (".png", ".pdf", ".xlsx", ".zip", ".gguf"):
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            rel = p.relative_to(ROOT_DIR).as_posix()
            for rx in forbidden:
                m = rx.search(txt)
                if m:
                    violations.append(f"{rel}: {m.group(0)!r}")
        self.assertEqual(violations, [], f"Legacy permissive license wording found: {violations}")


if __name__ == "__main__":
    unittest.main()
