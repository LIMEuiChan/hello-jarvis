// 3. 캘린더: 월간 달력(일요일 시작) + 고른 날짜의 일정
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Alert, Pressable, RefreshControl, ScrollView, Text, View } from 'react-native';
import { deleteItem, listItems } from '../api';
import { C, s } from '../theme';
import { covers, sortEvents, timeText, today, ymd } from '../utils';

const WEEK = ['일', '월', '화', '수', '목', '금', '토'];

export default function CalendarScreen({ focused }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [selected, setSelected] = useState(today());
  const [month, setMonth] = useState(() => {
    const d = new Date();
    return { y: d.getFullYear(), m: d.getMonth() };
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setItems(await listItems());
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (focused) load();
  }, [focused, load]);

  const events = useMemo(() => items.filter((it) => it.type === 'event' && it.date), [items]);

  // 달력 칸: 앞쪽 빈칸 + 1일~말일
  const cells = useMemo(() => {
    const first = new Date(month.y, month.m, 1);
    const last = new Date(month.y, month.m + 1, 0).getDate();
    const list = Array(first.getDay()).fill(null);
    for (let d = 1; d <= last; d++) list.push(ymd(new Date(month.y, month.m, d)));
    while (list.length % 7) list.push(null);
    return list;
  }, [month]);

  const dayEvents = sortEvents(events.filter((e) => covers(e, selected)));
  const move = (n) => setMonth(({ y, m }) => ({ y: m + n < 0 ? y - 1 : m + n > 11 ? y + 1 : y, m: (m + n + 12) % 12 }));

  const remove = (it) =>
    Alert.alert('일정 지우기', `"${it.title}"을(를) 지울까요?`, [
      { text: '취소' },
      {
        text: '지우기',
        style: 'destructive',
        onPress: async () => {
          try {
            await deleteItem(it.id);
            load();
          } catch (e) {
            Alert.alert('지우기 실패', e.message);
          }
        },
      },
    ]);

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.pad} refreshControl={<RefreshControl refreshing={loading} onRefresh={load} />}>
      <View style={[s.row, { justifyContent: 'space-between', marginBottom: 8 }]}>
        <Pressable onPress={() => move(-1)} hitSlop={12}>
          <Text style={{ fontSize: 22, color: C.navy }}>{'<'}</Text>
        </Pressable>
        <Text style={s.h1}>
          {month.y}년 {month.m + 1}월
        </Text>
        <Pressable onPress={() => move(1)} hitSlop={12}>
          <Text style={{ fontSize: 22, color: C.navy }}>{'>'}</Text>
        </Pressable>
      </View>

      <View style={[s.card, { padding: 8 }]}>
        <View style={s.row}>
          {WEEK.map((w, i) => (
            <Text key={w} style={{ flex: 1, textAlign: 'center', fontSize: 12, color: i === 0 ? C.red : C.sub, marginBottom: 4 }}>
              {w}
            </Text>
          ))}
        </View>
        {Array.from({ length: cells.length / 7 }, (_, r) => (
          <View key={r} style={s.row}>
            {cells.slice(r * 7, r * 7 + 7).map((day, i) => {
              if (!day) return <View key={i} style={{ flex: 1, height: 44 }} />;
              const count = events.filter((e) => covers(e, day)).length;
              const isSel = day === selected;
              const isToday = day === today();
              return (
                <Pressable key={day} style={{ flex: 1, height: 44, alignItems: 'center', justifyContent: 'center' }} onPress={() => setSelected(day)}>
                  <View
                    style={{
                      width: 32,
                      height: 32,
                      borderRadius: 16,
                      alignItems: 'center',
                      justifyContent: 'center',
                      backgroundColor: isSel ? C.navy : 'transparent',
                      borderWidth: isToday && !isSel ? 1 : 0,
                      borderColor: C.navy,
                    }}
                  >
                    <Text style={{ color: isSel ? '#fff' : i === 0 ? C.red : C.text }}>{Number(day.slice(8))}</Text>
                  </View>
                  {count > 0 && <View style={{ width: 5, height: 5, borderRadius: 3, backgroundColor: C.amber, marginTop: 1 }} />}
                </Pressable>
              );
            })}
          </View>
        ))}
      </View>

      <Text style={[s.label, { fontSize: 14, marginTop: 12 }]}>{selected} 일정</Text>
      {!!error && <Text style={s.error}>{error}</Text>}
      {dayEvents.length === 0 && !error && <Text style={s.empty}>이 날은 일정이 없어요.</Text>}
      {dayEvents.map((it) => (
        <Pressable key={it.id} style={s.card} onLongPress={() => remove(it)}>
          <Text style={{ fontSize: 16, fontWeight: '700', color: C.text }}>{it.title}</Text>
          <Text style={{ color: C.text, marginTop: 2 }}>
            {timeText(it)}
            {it.end_date ? ` · ${it.date} ~ ${it.end_date}` : ''}
          </Text>
          {it.items?.length > 0 && <Text style={s.sub}>준비물: {it.items.join(', ')}</Text>}
        </Pressable>
      ))}
      {dayEvents.length > 0 && <Text style={[s.sub, { textAlign: 'center' }]}>일정을 길게 누르면 지울 수 있어요</Text>}
    </ScrollView>
  );
}
