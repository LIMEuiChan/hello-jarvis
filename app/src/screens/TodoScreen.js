// 4. 할 일: 체크해서 완료 표시, 길게 눌러 지우기
import { useCallback, useEffect, useState } from 'react';
import { Alert, Pressable, RefreshControl, ScrollView, Text, View } from 'react-native';
import { deleteItem, listItems, updateItem } from '../api';
import { C, s } from '../theme';
import { sortTodos, today } from '../utils';

export default function TodoScreen({ focused }) {
  const [todos, setTodos] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const all = await listItems();
      setTodos(sortTodos(all.filter((it) => it.type === 'todo')));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (focused) load();
  }, [focused, load]);

  const toggle = async (it) => {
    try {
      await updateItem(it.id, { done: !it.done });
      load();
    } catch (e) {
      Alert.alert('바꾸기 실패', e.message);
    }
  };

  const remove = (it) =>
    Alert.alert('할 일 지우기', `"${it.title}"을(를) 지울까요?`, [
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

  const left = todos.filter((t) => !t.done).length;

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.pad} refreshControl={<RefreshControl refreshing={loading} onRefresh={load} />}>
      <Text style={s.h1}>할 일</Text>
      <Text style={[s.sub, { marginBottom: 12 }]}>남은 할 일 {left}개 · 길게 누르면 지울 수 있어요</Text>
      {!!error && <Text style={s.error}>{error}</Text>}
      {todos.length === 0 && !error && <Text style={s.empty}>할 일이 없어요.</Text>}
      {todos.map((it) => {
        const late = it.date && !it.done && it.date < today();
        return (
          <Pressable key={it.id} style={[s.card, s.row, it.done && { opacity: 0.5 }]} onPress={() => toggle(it)} onLongPress={() => remove(it)}>
            <View
              style={{
                width: 24,
                height: 24,
                borderRadius: 6,
                borderWidth: 2,
                borderColor: C.todo,
                backgroundColor: it.done ? C.todo : '#fff',
                marginRight: 12,
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              {it.done && <Text style={{ color: '#fff', fontWeight: '700' }}>✓</Text>}
            </View>
            <View style={{ flex: 1 }}>
              <Text style={{ fontSize: 16, color: C.text, textDecorationLine: it.done ? 'line-through' : 'none' }}>{it.title}</Text>
              <Text style={[s.sub, late && { color: C.red }]}>
                {it.date ? `마감 ${it.date}` : '마감일 없음'}
                {it.time ? ` · ${it.time}${it.end_time ? `~${it.end_time}` : ''}` : ''}
                {late ? ' · 지남' : ''}
              </Text>
            </View>
          </Pressable>
        );
      })}
    </ScrollView>
  );
}
