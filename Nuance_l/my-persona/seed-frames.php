<?php
declare(strict_types=1);

$allowedOrigins = ['http://127.0.0.1:3000', 'http://localhost:3000'];
$origin = $_SERVER['HTTP_ORIGIN'] ?? '';
if (in_array($origin, $allowedOrigins, true)) {
    header('Access-Control-Allow-Origin: ' . $origin);
    header('Vary: Origin');
}
header('Cache-Control: no-store, max-age=0');
header('X-Content-Type-Options: nosniff');

function jsonResponse(array $data, int $status = 200): never {
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($data, JSON_UNESCAPED_SLASHES | JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}

function embedRequest(): array {
    $url = trim((string)($_GET['url'] ?? ''));
    $title = trim((string)($_GET['title'] ?? 'Embedded SEED content'));
    $kind = strtolower(trim((string)($_GET['kind'] ?? 'auto')));
    if (strlen($url) > 2048 || filter_var($url, FILTER_VALIDATE_URL) === false) {
        throw new InvalidArgumentException('Enter a complete HTTP or HTTPS URL.');
    }
    $parts = parse_url($url);
    $scheme = strtolower((string)($parts['scheme'] ?? ''));
    if (!in_array($scheme, ['http', 'https'], true) || empty($parts['host']) || isset($parts['user']) || isset($parts['pass'])) {
        throw new InvalidArgumentException('Only HTTP/HTTPS URLs without embedded credentials can be framed.');
    }
    if (strlen($title) > 100) {
        $title = substr($title, 0, 100);
    }
    $path = strtolower((string)($parts['path'] ?? ''));
    if ($kind === 'auto') {
        $extension = strtolower(pathinfo($path, PATHINFO_EXTENSION));
        $kind = match ($extension) {
            'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'avif' => 'image',
            'mp4', 'webm', 'ogv', 'mov' => 'video',
            'mp3', 'wav', 'ogg', 'm4a', 'aac', 'flac' => 'audio',
            'pdf' => 'document',
            default => 'website',
        };
    }
    if (!in_array($kind, ['website', 'document', 'image', 'video', 'audio'], true)) {
        throw new InvalidArgumentException('Supported frame types: website, document, image, video, audio, or auto.');
    }
    return ['url' => $url, 'title' => $title !== '' ? $title : 'Embedded SEED content', 'kind' => $kind];
}

if ($_SERVER['REQUEST_METHOD'] === 'OPTIONS') {
    header('Access-Control-Allow-Methods: GET, OPTIONS');
    header('Access-Control-Allow-Headers: Content-Type');
    http_response_code(204);
    exit;
}
if ($_SERVER['REQUEST_METHOD'] !== 'GET') {
    jsonResponse(['error' => 'GET only'], 405);
}

$action = $_GET['action'] ?? 'frames';
if ($action === 'frames') {
    jsonResponse([
        'service' => 'SEED Frames',
        'version' => '1.2',
        'frames' => [
            ['id' => 'overview', 'label' => 'Overview', 'description' => 'Persona status and session controls', 'type' => 'panel'],
            ['id' => 'perception', 'label' => 'Vision and screen mirror', 'description' => 'Local camera and screen perception with AI feedback', 'type' => 'panel'],
            ['id' => 'microphone', 'label' => 'Microphone input', 'description' => 'Browser capture, input selection and live level test', 'type' => 'panel'],
            ['id' => 'devices', 'label' => 'Windows devices', 'description' => 'Detected audio, camera, Bluetooth and USB endpoints', 'type' => 'panel'],
            ['id' => 'storage', 'label' => 'Storage and privacy', 'description' => 'DPAPI status, local storage and mirror policy', 'type' => 'panel'],
            ['id' => 'logs', 'label' => 'Self-logs', 'description' => 'Locally protected persona transcript records', 'type' => 'panel'],
            ['id' => 'external-frame', 'label' => 'Websites and objects', 'description' => 'PHP-rendered website, document, image, video and audio frames', 'type' => 'embed'],
        ],
        'menus' => [
            'overview' => ['Focus persona session'],
            'perception' => ['Enable camera mirror', 'Share screen', 'Stop input', 'Send latest observations to Mira'],
            'microphone' => ['Refresh browser inputs', 'Test selected input', 'Use selected input for next session'],
            'devices' => ['Refresh Windows device inventory', 'Filter by device class', 'Inspect device status'],
            'storage' => ['Check C: primary', 'Check G: mirror', 'View protection policy'],
            'logs' => ['Refresh local logs', 'Self-review and log', 'Read recent logs into Mira (confirmation required)'],
            'external-frame' => ['Embed website or object', 'Open current URL in new tab', 'Clear embedded frame'],
        ],
    ]);
}

if ($action === 'devices') {
    $script = 'C:\\SEED_ROOT\\nuance_l\\my-persona\\device-inventory.ps1';
    $command = 'powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' . $script . '" 2>NUL';
    $raw = shell_exec($command);
    if (!is_string($raw) || trim($raw) === '') {
        jsonResponse([
            'source' => 'Windows Plug and Play',
            'devices' => [],
            'warning' => 'Windows returned no device inventory. Check PowerShell and device permissions.',
        ]);
    }
    $decoded = json_decode($raw, true);
    if (isset($decoded['name'])) {
        $decoded = [$decoded];
    }
    if (!is_array($decoded)) {
        jsonResponse(['error' => 'Windows device inventory could not be parsed'], 502);
    }
    $devices = [];
    foreach ($decoded as $device) {
        if (!is_array($device)) continue;
        $devices[] = [
            'name' => (string)($device['name'] ?? 'Unknown device'),
            'status' => (string)($device['status'] ?? 'Unknown'),
            'class' => (string)($device['class'] ?? 'Other'),
            'problem' => (string)($device['problem'] ?? ''),
        ];
    }
    jsonResponse([
        'source' => 'Windows Plug and Play',
        'checked_at' => gmdate('c'),
        'devices' => $devices,
        'warning' => null,
    ]);
}

if ($action === 'validate-embed') {
    try {
        jsonResponse(embedRequest());
    } catch (InvalidArgumentException $error) {
        jsonResponse(['error' => $error->getMessage()], 400);
    }
}

if ($action === 'render-embed') {
    try {
        $embed = embedRequest();
    } catch (InvalidArgumentException $error) {
        http_response_code(400);
        header('Content-Type: text/html; charset=utf-8');
        echo '<!doctype html><meta charset="utf-8"><p>' . htmlspecialchars($error->getMessage(), ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') . '</p>';
        exit;
    }

    $url = htmlspecialchars($embed['url'], ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
    $title = htmlspecialchars($embed['title'], ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
    $kind = $embed['kind'];
    header('Content-Type: text/html; charset=utf-8');
    header("Content-Security-Policy: default-src 'none'; img-src http: https: data:; media-src http: https:; frame-src http: https:; style-src 'unsafe-inline'; frame-ancestors http://127.0.0.1:3000 http://localhost:3000");
    echo '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' . $title . '</title>';
    echo '<style>html,body{margin:0;min-height:100%;background:#101820;color:#eaf0f5;font:14px system-ui,sans-serif}main{min-height:100vh;display:grid;place-items:center;padding:0;box-sizing:border-box}iframe{width:100%;height:100vh;min-height:420px;border:0;background:#fff}img{max-width:100%;max-height:100vh;object-fit:contain}video{width:100%;max-height:90vh}audio{width:min(96%,720px)}.fallback{position:fixed;bottom:0;right:0;padding:.5rem;background:#17232e}a{color:#9ed0f4}</style></head><body><main>';
    if ($kind === 'image') {
        echo '<img src="' . $url . '" alt="' . $title . '">';
    } elseif ($kind === 'video') {
        echo '<video controls playsinline preload="metadata" src="' . $url . '"></video>';
    } elseif ($kind === 'audio') {
        echo '<audio controls preload="metadata" src="' . $url . '"></audio>';
    } else {
        $sandbox = $kind === 'website' ? 'allow-scripts allow-forms allow-popups' : 'allow-scripts allow-downloads';
        echo '<iframe src="' . $url . '" title="' . $title . '" loading="lazy" sandbox="' . $sandbox . '" referrerpolicy="no-referrer" allowfullscreen></iframe>';
    }
    echo '</main><div class="fallback"><a href="' . $url . '" target="_blank" rel="noopener noreferrer">Open original in a new tab</a></div></body></html>';
    exit;
}

jsonResponse(['error' => 'Unknown SEED frame action'], 404);
