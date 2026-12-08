// 2. 확인 화면: 후보마다 수락 / 수정 / 거절 → 수락한 것만 저장
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Alert, BackHandler, Image, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { saveItems } from '../api';
import PhotoViewer from '../components/PhotoViewer';
import { C, s } from '../theme';
import { dateText, needsCheck, photosFor, sortEvents, sortTodos, timeText, validate } from '../utils';

function toKeyed(results) {
  const events = sortEvents(results.filter((r) => r.type === 'event'));
  const todos = sortTodos(results.filter((r) => r.type !== 'event'));
  return [...events, ...todos].map((r, i) => ({ ...r, _key: String(i), _decision: 'accept', _editing: false }));
}

export default function ReviewScreen({ scan, onSaved, onCancel }) {
  const [list, setList] = useState(() => toKeyed(scan.results));
  const [saving, setSaving] = useState(false);
  const sent = scan.photos || []; // 보낸 원본 사진 (#23)
  const [viewing, setViewing] = useState(null); // 크게 보는 사진 번호
  const openPhoto = (p) => setViewing(Math.max(0, sent.indexOf(p)));

  const patch = (key, changes) => setList((prev) => prev.map((it) => (it._key === key ? { ...it, ...changes } : it)));

  const accepted = list.filter((it) => it._decision === 'accept');

  // #23: Android 뒤로 가기·취소 버튼 → 바로 버리지 않고 한 번 묻는다.
  // BackHandler가 없으면 RN 기본 동작(앱 종료)이 일어나서 분석 결과가 날아간다.
  const askCancel = () => {
    if (saving) return;
    if (list.length === 0) return onCancel(); // 찾은 게 없으면 버릴 것도 없음
    Alert.alert('분석 결과를 버릴까요?', '저장하지 않은 일정은 사라져요.', [
      { text: '계속 확인', style: 'cancel' },
      { text: '버리기', style: 'destructive', onPress: onCancel },
    ]);
  };
  const askRef = useRef(askCancel);
  askRef.current = askCancel; // 리스너는 한 번만 달고, 늘 최신 상태로 묻게

  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      askRef.current();
      return true; // true = 우리가 처리했으니 앱을 닫지 마
    });
    return () => sub.remove(); // 확인 화면을 벗어나면 리스너도 뗀다 (다른 탭에선 기본 동작)
  }, []);

  const save = async () => {
    for (const it of accepted) {
      const msg = validate(it);
      if (msg) {
        Alert.alert(`"${it.title || '제목 없음'}" 확인 필요`, msg);
        patch(it._key, { _editing: true });
        return;
      }
    }
    setSaving(true);
    try {
      await saveItems(accepted.map((it) => ({ ...it, needs_check: false })));
      onSaved(accepted.length);
    } catch (e) {
      Alert.alert('저장 실패', e.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <View style={s.screen}>
      <ScrollView contentContainerStyle={s.pad}>
        <Text style={s.h1}>찾은 일정 확인</Text>
        <Text style={[s.sub, { marginBottom: 12 }]}>
          사진 {scan.photoCount}장 · {list.length}개 찾음
          {scan.ocrMs ? ` · OCR ${Math.round(scan.ocrMs)}ms` : ''} · {scan.backend}
        </Text>
        {sent.length > 0 && (
          // #23: 분석한 원본 사진. 눌러서 크게 보면서 아래 결과가 맞는지 비교한다
          <ScrollView horizontal style={{ marginBottom: 12 }} contentContainerStyle={{ gap: 8 }}>
            {sent.map((p, i) => (
              <Pressable key={p.uri + i} onPress={() => setViewing(i)}>
                <Image source={{ uri: p.uri }} style={{ width: 120, height: 160, borderRadius: 10, backgroundColor: C.line }} />
                <Text style={{ position: 'absolute', left: 8, bottom: 6, color: '#fff', fontWeight: '700',
                  textShadowColor: '#000', textShadowRadius: 3 }}>{sent.length > 1 ? `사진 ${i + 1}` : '원본 보기'}</Text>
              </Pressable>
            ))}
          </ScrollView>
        )}
        {list.length === 0 && <Text style={s.empty}>사진에서 일정을 찾지 못했어요.</Text>}
        {list.map((it) => (
          <ItemCard key={it._key} it={it} onPatch={(c) => patch(it._key, c)} sources={photosFor(it, sent)} sent={sent} onPhoto={openPhoto} />
        ))}
      </ScrollView>

      <PhotoViewer photos={sent} index={viewing} onClose={() => setViewing(null)} />

      <View style={[s.row, { gap: 10, padding: 16, borderTopWidth: 1, borderColor: C.line, backgroundColor: '#fff' }]}>
        <Pressable style={[s.btnGhost, { flex: 1, marginTop: 0 }]} onPress={askCancel}>
          <Text style={s.btnGhostText}>취소</Text>
        </Pressable>
        <Pressable
          style={[s.btn, { flex: 2, marginTop: 0, backgroundColor: accepted.length ? C.navy : C.line }]}
          onPress={save}
          disabled={!accepted.length || saving}
        >
          {saving ? <ActivityIndicator color="#fff" /> : <Text style={s.btnText}>수락한 {accepted.length}개 저장</Text>}
        </Pressable>
      </View>
    </View>
  );
}

function ItemCard({ it, onPatch, sources = [], sent = [], onPhoto }) {
  const check = needsCheck(it);
  const rejected = it._decision === 'reject';
  const isEvent = it.type === 'event';

  return (
    <View
      style={[
        s.card,
        check && !rejected && { borderColor: C.amber, backgroundColor: C.amberBg },
        rejected && { opacity: 0.45 },
      ]}
    >
      <View style={[s.row, { justifyContent: 'space-between' }]}>
        <View style={[s.row, { gap: 6, flexShrink: 1 }]}>
          <Badge text={isEvent ? '일정' : '할 일'} color={isEvent ? C.navy : C.todo} />
          {check && <Badge text="맞나요?" color={C.amber} />}
        </View>
        <Text style={s.sub}>확신도 {Math.round((it.source_conf ?? 1) * 100)}%</Text>
      </View>

      <View style={[s.row, { alignItems: 'flex-start', gap: 10, marginTop: 8 }]}>
        <View style={{ flex: 1 }}>
          <Text style={{ fontSize: 17, fontWeight: '700', color: C.text }}>{it.title || '(제목 없음)'}</Text>
          <Text style={{ color: C.text, marginTop: 2 }}>
            {dateText(it)} · {timeText(it)}
          </Text>
        </View>
        {sources.length > 0 && (
          // #23: 이 항목이 나온 사진. 누르면 크게
          <Pressable onPress={() => onPhoto(sources[0])} style={{ alignItems: 'center' }}>
            <Image source={{ uri: sources[0].uri }} style={{ width: 54, height: 72, borderRadius: 6, backgroundColor: C.line }} />
            <Text style={[s.sub, { fontSize: 11, marginTop: 2 }]}>
              {sources.length > 1
                ? `사진 ${sources.length}장`
                : sent.length > 1 ? `사진 ${sent.indexOf(sources[0]) + 1}` : '원본'}
            </Text>
          </Pressable>
        )}
      </View>
      {it.items?.length > 0 && <Text style={s.sub}>준비물: {it.items.join(', ')}</Text>}
      {it.warnings?.map((w, i) => (
        <Text key={i} style={{ color: '#8A5A00', fontSize: 13, marginTop: 2 }}>
          ! {w}
        </Text>
      ))}
      {isEvent && !it.date && <Text style={s.error}>날짜가 없어요. 수정에서 날짜를 넣어 주세요.</Text>}

      {it._editing && <EditForm it={it} onPatch={onPatch} />}

      <View style={[s.row, { gap: 8, marginTop: 10 }]}>
        <Choice label="수락" on={it._decision === 'accept'} color={C.green} onPress={() => onPatch({ _decision: 'accept' })} />
        <Choice label={it._editing ? '수정 닫기' : '수정'} on={it._editing} color={C.navy} onPress={() => onPatch({ _editing: !it._editing })} />
        <Choice label="거절" on={rejected} color={C.red} onPress={() => onPatch({ _decision: 'reject', _editing: false })} />
      </View>
    </View>
  );
}

function EditForm({ it, onPatch }) {
  const field = (key, label, placeholder) => (
    <View style={{ flex: 1 }}>
      <Text style={s.label}>{label}</Text>
      <TextInput
        style={s.input}
        value={it[key] || ''}
        placeholder={placeholder}
        placeholderTextColor="#aaa"
        onChangeText={(v) => onPatch({ [key]: v.trim() === '' ? null : v })}
      />
    </View>
  );

  return (
    <View style={{ marginTop: 10, paddingTop: 6, borderTopWidth: 1, borderColor: C.line }}>
      <Text style={s.label}>종류</Text>
      <View style={[s.row, { gap: 8 }]}>
        <Choice label="일정" on={it.type === 'event'} color={C.navy} onPress={() => onPatch({ type: 'event' })} />
        <Choice label="할 일" on={it.type !== 'event'} color={C.todo} onPress={() => onPatch({ type: 'todo' })} />
      </View>
      <Text style={s.label}>제목</Text>
      <TextInput style={s.input} value={it.title} onChangeText={(v) => onPatch({ title: v })} />
      <View style={[s.row, { gap: 8 }]}>
        {field('date', it.type === 'event' ? '날짜' : '마감일 (선택)', '2026-12-08')}
        {field('end_date', '끝 날짜 (선택)', '2026-12-09')}
      </View>
      <View style={[s.row, { gap: 8 }]}>
        {field('time', '시작 시간 (선택)', '10:00')}
        {field('end_time', '끝 시간 (선택)', '17:00')}
      </View>
      <Text style={s.label}>준비물 (쉼표로 구분)</Text>
      <TextInput
        style={s.input}
        value={(it.items || []).join(', ')}
        placeholder="도시락, 우비"
        placeholderTextColor="#aaa"
        onChangeText={(v) => onPatch({ items: v.split(',').map((x) => x.trim()).filter(Boolean) })}
      />
    </View>
  );
}

function Badge({ text, color }) {
  return (
    <View style={{ backgroundColor: color, borderRadius: 6, paddingHorizontal: 8, paddingVertical: 2 }}>
      <Text style={{ color: '#fff', fontSize: 12, fontWeight: '700' }}>{text}</Text>
    </View>
  );
}

function Choice({ label, on, color, onPress }) {
  return (
    <Pressable
      onPress={onPress}
      style={{
        flex: 1,
        paddingVertical: 8,
        borderRadius: 8,
        alignItems: 'center',
        borderWidth: 1,
        borderColor: color,
        backgroundColor: on ? color : '#fff',
      }}
    >
      <Text style={{ color: on ? '#fff' : color, fontWeight: '600' }}>{label}</Text>
    </Pressable>
  );
}
