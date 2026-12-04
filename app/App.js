// 헬로 자비스 앱: 아래 탭 4개 (불러오기 / 캘린더 / 할 일 / 설정) + 분석 후 확인 화면
import { useState } from 'react';
import { Alert, Pressable, Text, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import ScanScreen from './src/screens/ScanScreen';
import ReviewScreen from './src/screens/ReviewScreen';
import CalendarScreen from './src/screens/CalendarScreen';
import TodoScreen from './src/screens/TodoScreen';
import SettingsScreen from './src/screens/SettingsScreen';
import { C } from './src/theme';

const TABS = [
  { key: 'scan', label: '불러오기' },
  { key: 'calendar', label: '캘린더' },
  { key: 'todo', label: '할 일' },
  { key: 'settings', label: '설정' },
];

export default function App() {
  const [tab, setTab] = useState('scan');
  const [scan, setScan] = useState(null); // 분석 결과가 있으면 확인 화면을 띄운다

  const onSaved = (n) => {
    setScan(null);
    setTab('calendar');
    Alert.alert('저장 완료', `${n}개를 저장했어요.`);
  };

  return (
    <SafeAreaProvider>
      <SafeAreaView style={{ flex: 1, backgroundColor: '#fff' }} edges={['top', 'bottom']}>
        <StatusBar style="dark" />
        <View style={{ paddingHorizontal: 16, paddingVertical: 10, borderBottomWidth: 1, borderColor: C.line }}>
          <Text style={{ fontSize: 18, fontWeight: '800', color: C.navy }}>헬로 자비스</Text>
        </View>

        <View style={{ flex: 1 }}>
          {scan ? (
            <ReviewScreen scan={scan} onSaved={onSaved} onCancel={() => setScan(null)} />
          ) : (
            <>
              {tab === 'scan' && <ScanScreen focused onScanned={setScan} />}
              {tab === 'calendar' && <CalendarScreen focused />}
              {tab === 'todo' && <TodoScreen focused />}
              {tab === 'settings' && <SettingsScreen />}
            </>
          )}
        </View>

        {!scan && (
          <View style={{ flexDirection: 'row', borderTopWidth: 1, borderColor: C.line, backgroundColor: '#fff' }}>
            {TABS.map((t) => (
              <Pressable key={t.key} style={{ flex: 1, paddingVertical: 14, alignItems: 'center' }} onPress={() => setTab(t.key)}>
                <Text style={{ color: tab === t.key ? C.navy : C.sub, fontWeight: tab === t.key ? '800' : '500' }}>{t.label}</Text>
                {tab === t.key && <View style={{ height: 3, width: 24, backgroundColor: C.amber, borderRadius: 2, marginTop: 4 }} />}
              </Pressable>
            ))}
          </View>
        )}
      </SafeAreaView>
    </SafeAreaProvider>
  );
}
