// Страница видеозвонка (ADR-0065). Отдельная от интерфейса оператора: клиент открывает
// её по ссылке с телефона, поэтому здесь только LiveKit, без React и Mantine.
//
// Адрес:
//   /app/call.html#<код>          — клиент, код из ссылки;
//   /app/call.html#trainer=<id>   — владелец, вход по своему токену оператора.
import './call.css';

import createClient from 'openapi-fetch';
import {
  AudioPresets,
  ConnectionQuality,
  DisconnectReason,
  isBrowserSupported,
  LocalVideoTrack,
  Room,
  RoomEvent,
  Track,
  VideoPreset,
  VideoPresets,
  type RemoteTrack,
  type RoomOptions,
} from 'livekit-client';

import type { components, paths } from '../api/schema';

type Entry = components['schemas']['CallEntryOut'];

// Тот же ключ, что в auth/token.ts: модуль не импортируется, чтобы не тянуть React.
const TOKEN_KEY = 'bow.operatorToken';

const api = createClient<paths>({ baseUrl: '' });

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const screen = $('screen');
const title = $('title');
const message = $('message');
const action = $<HTMLButtonElement>('action');
const notice = $('notice');
const quality = $('quality');
const remote = $('remote');
const local = $('local');
const controls = $('controls');
const mic = $<HTMLButtonElement>('mic');
const camera = $<HTMLButtonElement>('camera');
const flip = $<HTMLButtonElement>('flip');
const leave = $<HTMLButtonElement>('leave');

type Mode = { kind: 'client'; code: string } | { kind: 'trainer'; callId: string };

function readMode(): Mode | null {
  const hash = decodeURIComponent(window.location.hash.slice(1));
  if (hash.startsWith('trainer=')) {
    return { kind: 'trainer', callId: hash.slice('trainer='.length) };
  }
  return hash ? { kind: 'client', code: hash } : null;
}

const mode = readMode();
const peerName = mode?.kind === 'trainer' ? 'клиента' : 'тренера';
let room: Room | null = null;
let facingMode: 'user' | 'environment' = 'user';

// Слабый канал (ADR-0066). Пропускную способность меряет сам WebRTC (оценка по задержке
// пакетов, GCC) и при росте очереди сразу снижает битрейт видео — так картинка не
// отстаёт. Звук — речь 24 кбит/с с избыточностью (RED) и высоким приоритетом, его
// битрейт не снижается. Видео — три слоя simulcast: сервер шлёт каждому слой, который
// влезает в его канал, а если не влезает и нижний — ставит видео на паузу, звук идёт.
const roomOptions: RoomOptions = {
  adaptiveStream: true,
  dynacast: true,
  publishDefaults: {
    audioPreset: { ...AudioPresets.speech, priority: 'high' },
    red: true,
    dtx: true,
    videoEncoding: VideoPresets.h720.encoding,
    // Нижний слой — для мобильного интернета: 180p, 15 кадров, 120 кбит/с.
    videoSimulcastLayers: [new VideoPreset(320, 180, 120_000, 15), VideoPresets.h360],
    // Упражнения — движение: при нехватке канала теряем чёткость, а не плавность.
    degradationPreference: 'maintain-framerate',
  },
};

function show(heading: string, text: string, button?: { label: string; onClick: () => void }) {
  screen.hidden = false;
  screen.classList.remove('overlay');
  title.textContent = heading;
  message.textContent = text;
  action.hidden = !button;
  if (button) {
    action.disabled = false;
    action.textContent = button.label;
    action.onclick = button.onClick;
  }
}

/** Подпись поверх звонка, пока собеседника нет или звук ждёт нажатия. */
function overlay(text: string | null, button?: { label: string; onClick: () => void }) {
  screen.hidden = text === null;
  screen.classList.add('overlay');
  title.textContent = '';
  message.textContent = text ?? '';
  action.hidden = !button;
  if (button) {
    action.textContent = button.label;
    action.onclick = button.onClick;
  }
}

function flash(text: string | null) {
  notice.hidden = text === null;
  notice.textContent = text ?? '';
}

async function fetchEntry(current: Mode): Promise<Entry | string> {
  try {
    const { data, response } =
      current.kind === 'client'
        ? await api.POST('/api/v1/calls/entry', { body: { code: current.code } })
        : await api.POST('/api/v1/calls/{call_id}/entry', {
            params: { path: { call_id: current.callId } },
            headers: { Authorization: `Bearer ${localStorage.getItem(TOKEN_KEY) ?? ''}` },
          });
    if (data) {
      return data;
    }
    if (response.status === 503) {
      return 'Видеосвязь временно недоступна. Попробуйте позже.';
    }
    if (current.kind === 'trainer') {
      return response.status === 401
        ? 'Войдите в интерфейс «Базы здоровья» в этом браузере и откройте звонок снова.'
        : 'Звонок завершён или ссылка истекла. Создайте новую ссылку.';
    }
    return 'Ссылка недействительна: срок истёк или звонок завершён. Попросите у тренера новую ссылку.';
  } catch {
    return 'Нет связи с сервером. Проверьте интернет и попробуйте снова.';
  }
}

async function join() {
  if (!mode) {
    return;
  }
  action.disabled = true;
  message.textContent = 'Подключение…';
  const entry = await fetchEntry(mode);
  if (typeof entry === 'string') {
    show('Не удалось подключиться', entry, { label: 'Попробовать снова', onClick: join });
    return;
  }

  room = new Room(roomOptions);
  room
    .on(RoomEvent.TrackSubscribed, attachRemote)
    .on(RoomEvent.TrackUnsubscribed, (track: RemoteTrack) => track.detach().forEach((el) => el.remove()))
    .on(RoomEvent.ParticipantConnected, updateWaiting)
    .on(RoomEvent.ParticipantDisconnected, updateWaiting)
    .on(RoomEvent.ConnectionQualityChanged, updateQuality)
    .on(RoomEvent.TrackStreamStateChanged, updateQuality)
    .on(RoomEvent.Reconnecting, () => flash('Связь прервалась, переподключаемся…'))
    .on(RoomEvent.Reconnected, () => flash(null))
    .on(RoomEvent.AudioPlaybackStatusChanged, updateWaiting)
    .on(RoomEvent.Disconnected, onDisconnected);

  try {
    await room.connect(entry.url, entry.token);
  } catch {
    room = null;
    show('Не удалось подключиться', 'Сервер видеосвязи недоступен. Попробуйте ещё раз.', {
      label: 'Попробовать снова',
      onClick: join,
    });
    return;
  }

  controls.hidden = false;
  updateWaiting();
  try {
    await room.localParticipant.enableCameraAndMicrophone();
  } catch {
    flash('Нет доступа к камере или микрофону. Разрешите их в настройках браузера — без них вас не увидят и не услышат.');
  }
  showLocalVideo();
  await updateFlip();
  syncButtons();
}

function attachRemote(track: RemoteTrack) {
  if (track.kind === Track.Kind.Video) {
    // Заменяем только видео: <audio>, вынутый из документа, браузер ставит на паузу,
    // а микрофон собеседника обычно приходит раньше камеры.
    remote.querySelectorAll('video').forEach((el) => el.remove());
    remote.appendChild(track.attach());
  } else if (track.kind === Track.Kind.Audio) {
    remote.appendChild(track.attach());
  }
  updateWaiting();
}

function updateWaiting() {
  updateQuality();
  if (!room) {
    return;
  }
  if (room.remoteParticipants.size === 0) {
    remote.replaceChildren();
    overlay(`Ждём ${peerName}…`);
  } else if (!room.canPlaybackAudio) {
    // Браузер не дал включить звук без нажатия (политика автовоспроизведения).
    overlay('Нажмите, чтобы включить звук', {
      label: 'Включить звук',
      onClick: () => void room?.startAudio(),
    });
  } else {
    overlay(null);
  }
}

const isWeak = (value: ConnectionQuality) =>
  value === ConnectionQuality.Poor || value === ConnectionQuality.Lost;

/** Подпись о слабой связи: чья она и что с видео. */
function updateQuality() {
  const peer = room?.remoteParticipants.values().next().value;
  const video = peer?.getTrackPublication(Track.Source.Camera)?.track;
  let text: string | null = null;
  if (video?.streamState === Track.StreamState.Paused) {
    text = `Слабая связь: видео ${peerName} на паузе, звук идёт`;
  } else if (room && isWeak(room.localParticipant.connectionQuality)) {
    text = 'Слабый интернет у вас — качество видео снижено';
  } else if (peer && isWeak(peer.connectionQuality)) {
    text = `Слабый интернет у ${peerName} — качество видео снижено`;
  }
  quality.hidden = text === null;
  quality.textContent = text ?? '';
}

function showLocalVideo() {
  const publication = room?.localParticipant.getTrackPublication(Track.Source.Camera);
  const track = publication?.track;
  local.hidden = !track;
  if (track) {
    const video = track.attach();
    video.muted = true;
    local.replaceChildren(video);
    local.classList.toggle('mirrored', facingMode === 'user');
  }
}

async function updateFlip() {
  // Кнопка «Сменить камеру» — только если камер больше одной (телефон).
  const cameras = await Room.getLocalDevices('videoinput').catch(() => []);
  flip.hidden = cameras.length < 2;
}

function syncButtons() {
  const participant = room?.localParticipant;
  mic.setAttribute('aria-pressed', String(participant?.isMicrophoneEnabled ?? false));
  camera.setAttribute('aria-pressed', String(participant?.isCameraEnabled ?? false));
  mic.textContent = participant?.isMicrophoneEnabled ? 'Микрофон' : 'Микрофон выкл.';
  camera.textContent = participant?.isCameraEnabled ? 'Камера' : 'Камера выкл.';
}

mic.onclick = async () => {
  const participant = room?.localParticipant;
  if (participant) {
    await participant.setMicrophoneEnabled(!participant.isMicrophoneEnabled).catch(() => undefined);
    syncButtons();
  }
};

camera.onclick = async () => {
  const participant = room?.localParticipant;
  if (participant) {
    await participant.setCameraEnabled(!participant.isCameraEnabled).catch(() => undefined);
    showLocalVideo();
    syncButtons();
  }
};

flip.onclick = async () => {
  const track = room?.localParticipant.getTrackPublication(Track.Source.Camera)?.track;
  if (track instanceof LocalVideoTrack) {
    facingMode = facingMode === 'user' ? 'environment' : 'user';
    await track.restartTrack({ facingMode }).catch(() => undefined);
    showLocalVideo();
  }
};

leave.onclick = () => void room?.disconnect();

function onDisconnected(reason?: DisconnectReason) {
  room = null;
  controls.hidden = true;
  local.hidden = true;
  remote.replaceChildren();
  local.replaceChildren();
  flash(null);
  updateQuality();
  if (reason === DisconnectReason.ROOM_DELETED) {
    show('Звонок завершён', 'Тренер завершил звонок. До свидания!');
  } else if (reason === DisconnectReason.DUPLICATE_IDENTITY) {
    show('Звонок открыт на другом устройстве', 'Здесь звонок закрыт.', {
      label: 'Вернуться сюда',
      onClick: join,
    });
  } else if (reason === DisconnectReason.CLIENT_INITIATED) {
    show('Вы вышли из звонка', '', { label: 'Вернуться', onClick: join });
  } else {
    show('Связь потеряна', 'Проверьте интернет и подключитесь снова.', {
      label: 'Подключиться',
      onClick: join,
    });
  }
}

if (!mode) {
  show('Ссылка неполная', 'Откройте ссылку на звонок целиком, как её прислал тренер.');
} else if (!isBrowserSupported()) {
  show(
    'Браузер не поддерживает видеосвязь',
    'Откройте ссылку в Chrome, Safari, Firefox или Яндекс Браузере. Если ссылка открылась внутри мессенджера — выберите «Открыть в браузере».',
  );
} else {
  // Нажатие нужно браузеру, чтобы спросить камеру и микрофон и включить звук.
  show(
    mode.kind === 'trainer' ? 'Звонок с клиентом' : 'Видеозвонок с тренером',
    'Браузер спросит доступ к камере и микрофону — разрешите его.',
    { label: 'Подключиться', onClick: join },
  );
}
