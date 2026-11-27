// Страница видеозвонка (ADR-0065). Отдельная от интерфейса оператора: клиент открывает
// её по ссылке с телефона, поэтому здесь только LiveKit, без React и Mantine.
//
// Адрес:
//   /app/call.html#<код>          — клиент, код из ссылки;
//   /app/call.html#trainer=<id>   — владелец, вход по своему токену оператора.
//
// Групповой звонок (ADR-0067): тренер видит сетку клиентов, клиенты — только тренера.
import './call.css';

import createClient from 'openapi-fetch';
import {
  AudioPresets,
  ConnectionQuality,
  createLocalTracks,
  DisconnectReason,
  isBrowserSupported,
  LocalVideoTrack,
  Room,
  RoomEvent,
  Track,
  VideoPreset,
  VideoPresets,
  type Participant,
  type RemoteParticipant,
  type RemoteTrack,
  type RemoteTrackPublication,
  type RoomOptions,
} from 'livekit-client';

import type { components, paths } from '../api/schema';

type Entry = components['schemas']['CallEntryOut'];
type Kind = Entry['kind'];

// Тот же ключ, что в auth/token.ts: модуль не импортируется, чтобы не тянуть React.
const TOKEN_KEY = 'bow.operatorToken';
// Групповой звонок (ADR-0067): ключ устройства — с ним переподключение с этого браузера
// не плодит двойников, — и имя клиента, чтобы не вводить его каждый раз.
const DEVICE_KEY = 'bow.callDevice';
const NAME_KEY = 'bow.callName';
// Имя тренера в комнате — `TRAINER` в calls.py.
const TRAINER = 'trainer';
// В сетке тренер получает от каждого клиента нижний слой (180p, ~120 кбит/с): так
// приём на 10 клиентов — ~1,5 Мбит/с. Развёрнутый на весь экран клиент — до 720p.
const TILE_SIZE = { width: 320, height: 180 };
const FOCUS_SIZE = { width: 1280, height: 720 };

const api = createClient<paths>({ baseUrl: '' });

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const screen = $('screen');
const title = $('title');
const message = $('message');
const action = $<HTMLButtonElement>('action');
const nameInput = $<HTMLInputElement>('name');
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
let kind: Kind = 'individual';
let room: Room | null = null;
let facingMode: 'user' | 'environment' = 'user';

const isGroupTrainer = () => mode?.kind === 'trainer' && kind === 'group';
const peerName = () =>
  mode?.kind !== 'trainer' ? 'тренера' : kind === 'group' ? 'клиентов' : 'клиента';

function deviceKey(): string {
  let key = localStorage.getItem(DEVICE_KEY);
  if (!key) {
    const bytes = crypto.getRandomValues(new Uint8Array(24));
    key = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
    localStorage.setItem(DEVICE_KEY, key);
  }
  return key;
}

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
  nameInput.hidden = true;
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
  nameInput.hidden = true;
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

const authHeaders = () => ({
  Authorization: `Bearer ${localStorage.getItem(TOKEN_KEY) ?? ''}`,
});

/** Ответ на вход: данные, просьба ввести имя (групповой звонок) или текст ошибки. */
async function fetchEntry(current: Mode): Promise<Entry | 'name' | string> {
  try {
    const { data, error, response } =
      current.kind === 'client'
        ? await api.POST('/api/v1/calls/entry', {
            body: {
              code: current.code,
              device: deviceKey(),
              name: localStorage.getItem(NAME_KEY),
            },
          })
        : await api.POST('/api/v1/calls/{call_id}/entry', {
            params: { path: { call_id: current.callId } },
            headers: authHeaders(),
          });
    if (data) {
      return data;
    }
    if (response.status === 503) {
      return 'Видеосвязь временно недоступна. Попробуйте позже.';
    }
    if (error && 'error' in error && error.error === 'CallNameRequired') {
      return 'name';
    }
    if (response.status === 409) {
      return 'В группе нет свободных мест. Напишите тренеру.';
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
  if (entry === 'name') {
    askName();
    return;
  }
  if (typeof entry === 'string') {
    show('Не удалось подключиться', entry, { label: 'Попробовать снова', onClick: join });
    return;
  }
  kind = entry.kind;
  // Клиент группового звонка подписывается только на тренера (ADR-0067).
  const onlyTrainer = mode.kind === 'client' && kind === 'group';
  remote.classList.toggle('grid', isGroupTrainer());

  room = new Room(roomOptions);
  room
    .on(RoomEvent.TrackSubscribed, attachRemote)
    .on(RoomEvent.TrackUnsubscribed, (track: RemoteTrack) => track.detach().forEach((el) => el.remove()))
    .on(RoomEvent.TrackPublished, (publication, participant) => {
      if (onlyTrainer && participant.identity === TRAINER) {
        publication.setSubscribed(true);
      }
    })
    .on(RoomEvent.ParticipantConnected, (participant) => {
      if (onlyTrainer && participant.identity === TRAINER) {
        subscribeAll(participant);
      }
      if (isGroupTrainer()) {
        tileOf(participant);
      }
      updateWaiting();
    })
    .on(RoomEvent.ParticipantDisconnected, (participant) => {
      tiles.get(participant.identity)?.root.remove();
      tiles.delete(participant.identity);
      layoutGrid();
      updateWaiting();
    })
    .on(RoomEvent.ConnectionQualityChanged, updateQuality)
    .on(RoomEvent.TrackStreamStateChanged, updateQuality)
    .on(RoomEvent.Reconnecting, () => flash('Связь прервалась, переподключаемся…'))
    .on(RoomEvent.Reconnected, () => flash(null))
    .on(RoomEvent.AudioPlaybackStatusChanged, updateWaiting)
    .on(RoomEvent.Disconnected, onDisconnected);

  // Камера и микрофон — до входа в комнату, пока звука собеседника ещё нет. На iPhone
  // включение микрофона переводит звук телефона в режим разговора, и звук, который уже
  // играет, замолкает: клиент, вошедший после тренера, видел его, но не слышал.
  // Страница, которая снимает микрофон, к тому же может включать звук без нажатия.
  const tracks = await createLocalTracks({ audio: true, video: true }).catch(() => []);

  try {
    await room.connect(entry.url, entry.token, { autoSubscribe: !onlyTrainer });
  } catch {
    tracks.forEach((track) => track.stop());
    room = null;
    show('Не удалось подключиться', 'Сервер видеосвязи недоступен. Попробуйте ещё раз.', {
      label: 'Попробовать снова',
      onClick: join,
    });
    return;
  }

  if (onlyTrainer) {
    // До публикации камеры: другие клиенты не смогут подписаться на неё и на микрофон.
    room.localParticipant.setTrackSubscriptionPermissions(false, [
      { participantIdentity: TRAINER, allowAll: true },
    ]);
    const trainer = room.remoteParticipants.get(TRAINER);
    if (trainer) {
      subscribeAll(trainer);
    }
  }
  if (isGroupTrainer()) {
    room.remoteParticipants.forEach((participant) => tileOf(participant));
  }

  controls.hidden = false;
  updateWaiting();
  const participant = room.localParticipant;
  const published = await Promise.all(tracks.map((track) => participant.publishTrack(track))).then(
    () => tracks.length > 0,
    () => false,
  );
  if (!published) {
    flash('Нет доступа к камере или микрофону. Разрешите их в настройках браузера — без них вас не увидят и не услышат.');
  }
  showLocalVideo();
  await updateFlip();
  syncButtons();
}

function askName() {
  show('Групповой звонок', 'Как вас зовут? Имя увидит тренер.', {
    label: 'Войти',
    onClick: () => {
      const name = nameInput.value.trim();
      if (!name) {
        nameInput.focus();
        return;
      }
      localStorage.setItem(NAME_KEY, name);
      void join();
    },
  });
  nameInput.value = localStorage.getItem(NAME_KEY) ?? '';
  nameInput.hidden = false;
  nameInput.focus();
}

function subscribeAll(participant: RemoteParticipant) {
  participant.trackPublications.forEach((publication) => publication.setSubscribed(true));
}

// Сетка клиентов у тренера группового звонка (ADR-0067).
type Tile = { root: HTMLElement; label: HTMLElement; muted: boolean };
const tiles = new Map<string, Tile>();
let focused: string | null = null;

function tileOf(participant: RemoteParticipant): Tile {
  const found = tiles.get(participant.identity);
  if (found) {
    return found;
  }
  const root = document.createElement('div');
  root.className = 'tile';
  const label = document.createElement('span');
  label.className = 'label';
  const sound = document.createElement('button');
  sound.type = 'button';
  sound.textContent = 'Звук';
  sound.setAttribute('aria-pressed', 'true');
  const removeButton = document.createElement('button');
  removeButton.type = 'button';
  removeButton.className = 'leave';
  removeButton.textContent = 'Отключить';
  const bar = document.createElement('div');
  bar.className = 'bar';
  bar.append(label, sound, removeButton);
  root.append(bar);
  const tile: Tile = { root, label, muted: false };
  tiles.set(participant.identity, tile);
  remote.append(root);

  // Нажатие на видео — клиент на весь экран и в 720p; ещё нажатие — обратно в сетку.
  root.onclick = (event) => {
    if (!bar.contains(event.target as Node)) {
      focused = focused === participant.identity ? null : participant.identity;
      layoutGrid();
    }
  };
  sound.onclick = () => {
    // Только у себя: микрофон клиента не выключается, тренера он слышит по-прежнему.
    tile.muted = !tile.muted;
    sound.setAttribute('aria-pressed', String(!tile.muted));
    root.querySelectorAll('audio').forEach((el) => (el.muted = tile.muted));
  };
  removeButton.onclick = () => void removeClient(participant);
  updateTile(participant);
  layoutGrid();
  return tile;
}

async function removeClient(participant: Participant) {
  if (mode?.kind !== 'trainer') {
    return;
  }
  const name = participant.name || 'клиента';
  if (!window.confirm(`Отключить ${name} от звонка? По ссылке можно будет войти снова.`)) {
    return;
  }
  const { response } = await api
    .DELETE('/api/v1/calls/{call_id}/participants/{identity}', {
      params: { path: { call_id: mode.callId, identity: participant.identity } },
      headers: authHeaders(),
    })
    .catch(() => ({ response: null }));
  if (!response?.ok) {
    flash('Не удалось отключить клиента. Попробуйте ещё раз.');
  }
}

/** Подпись под видео клиента: имя и, если есть, что со связью. */
function updateTile(participant: Participant) {
  const tile = tiles.get(participant.identity);
  if (!tile) {
    return;
  }
  const video = participant.getTrackPublication(Track.Source.Camera)?.track;
  const state =
    video?.streamState === Track.StreamState.Paused
      ? ' · видео на паузе'
      : isWeak(participant.connectionQuality)
        ? ' · слабая связь'
        : !participant.isCameraEnabled
          ? ' · камера выкл.'
          : '';
  tile.label.textContent = (participant.name || 'Клиент') + state;
}

function layoutGrid() {
  if (focused && !tiles.has(focused)) {
    focused = null;
  }
  const columns = Math.max(1, Math.ceil(Math.sqrt(tiles.size)));
  const rows = Math.max(1, Math.ceil(tiles.size / columns));
  remote.style.gridTemplateColumns = focused ? '1fr' : `repeat(${columns}, 1fr)`;
  remote.style.gridTemplateRows = focused ? '1fr' : `repeat(${rows}, 1fr)`;
  tiles.forEach((tile, identity) => {
    tile.root.hidden = focused !== null && focused !== identity;
    room?.remoteParticipants
      .get(identity)
      ?.getTrackPublication(Track.Source.Camera)
      ?.setVideoDimensions(focused === identity ? FOCUS_SIZE : TILE_SIZE);
  });
}

function attachRemote(
  track: RemoteTrack,
  publication: RemoteTrackPublication,
  participant: RemoteParticipant,
) {
  if (isGroupTrainer()) {
    const tile = tileOf(participant);
    if (track.kind === Track.Kind.Video) {
      tile.root.querySelectorAll('video').forEach((el) => el.remove());
      tile.root.prepend(track.attach());
      publication.setVideoDimensions(focused === participant.identity ? FOCUS_SIZE : TILE_SIZE);
    } else if (track.kind === Track.Kind.Audio) {
      const el = track.attach();
      el.muted = tile.muted;
      tile.root.append(el);
    }
    updateTile(participant);
    updateWaiting();
    return;
  }
  if (mode?.kind === 'client' && participant.identity !== TRAINER) {
    return; // клиенту группового звонка — только тренер
  }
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
  const waiting =
    mode?.kind === 'client'
      ? !room.remoteParticipants.has(TRAINER)
      : room.remoteParticipants.size === 0;
  if (waiting) {
    if (!isGroupTrainer()) {
      remote.replaceChildren();
    }
    overlay(`Ждём ${peerName()}…`);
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
  // В сетке о связи каждого клиента говорит подпись под его видео.
  if (isGroupTrainer()) {
    room?.remoteParticipants.forEach(updateTile);
  }
  const peer =
    mode?.kind === 'client'
      ? room?.remoteParticipants.get(TRAINER)
      : isGroupTrainer()
        ? undefined
        : room?.remoteParticipants.values().next().value;
  const video = peer?.getTrackPublication(Track.Source.Camera)?.track;
  let text: string | null = null;
  if (video?.streamState === Track.StreamState.Paused) {
    text = `Слабая связь: видео ${peerName()} на паузе, звук идёт`;
  } else if (room && isWeak(room.localParticipant.connectionQuality)) {
    text = 'Слабый интернет у вас — качество видео снижено';
  } else if (peer && isWeak(peer.connectionQuality)) {
    text = `Слабый интернет у ${peerName()} — качество видео снижено`;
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

nameInput.onkeydown = (event) => {
  if (event.key === 'Enter') {
    action.click();
  }
};

function onDisconnected(reason?: DisconnectReason) {
  room = null;
  controls.hidden = true;
  local.hidden = true;
  remote.replaceChildren();
  remote.classList.remove('grid');
  remote.removeAttribute('style');
  tiles.clear();
  focused = null;
  local.replaceChildren();
  flash(null);
  updateQuality();
  if (reason === DisconnectReason.PARTICIPANT_REMOVED) {
    show('Вы отключены от звонка', 'Тренер отключил вас от звонка.');
  } else if (reason === DisconnectReason.ROOM_DELETED) {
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
    mode.kind === 'trainer' ? 'Звонок' : 'Видеозвонок с тренером',
    'Браузер спросит доступ к камере и микрофону — разрешите его.',
    { label: 'Подключиться', onClick: join },
  );
}
